#!/usr/bin/env python3
"""PowCheck Norge: henter varslet og modellert snøfall for Norge fra Open-Meteo og skriver data for norge/-siden.

Bruk: python3 tools/norge_fetch.py DATAMAPPE        (for eksempel data/norge)

Kjøres av GitHub Actions (.github/workflows/norge.yml) rett etter Open-Meteo-jobben for Alpene, altså ved hver
planlagte oppdatering (kl. 07:30 og 19:05 norsk tid), og når dette skriptet endres. Jobben legger resultatet rett i
data/norge/ på main.

Henter timesverdier for snøfall for 11 modeller fra 7 døgn før siste kjøretidspunkt (kl. 07 eller 19 norsk tid,
T0) til 14 døgn etter, for stedene i STEDER og et rutenett på 25 km over fastlands-Norge (GRID). Fremover lagres
12-timersblokker fra T0; bakover (modellert, ikke målt) 12-timersblokker før T0. For stedene hentes også
ECMWF-ensemblet (51 medlemmer) og percentiler regnes ut som for Alpene.

Filer i DATAMAPPE:
  latest.json   stedene: blokker per modell fremover (b) og bakover (pb), ensemblet (eps), modellenes kjøretid
  grid.json     rutenettet: snøen per 12 timer fremover (fd, i mm) og summer for 12 t … 7 døgn bakover (p, i cm), per modell
  version.json  tidspunktet siden bruker for å se at det finnes nye data
  ensdogn.json  ensemblets 10-, 50- og 90-persentil for hvert døgn 1–14, bare fra de faste kjøringene (til tools/norge_fasit.py)
  arkiv/ÅÅÅÅ-MM.json  for hver kjøring: døgnsummer dag 1–5 per sted og modell, og modellert snø siste døgn

Med hemmeligheten OPEN_METEO_API_KEY går forespørslene til kundeserveren (API Standard). Ensemble-API-et dekkes
ikke av Standard og hentes fra den åpne serveren uten nøkkel, som for Alpene. Nøkkelen skrives aldri til fil eller logg.
Får verken steder eller rutenett data, avslutter skriptet med kode 1 uten å skrive noe.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC, OSLO = timezone.utc, ZoneInfo('Europe/Oslo')
HDR = {'User-Agent': 'PowCheck/1.0 (+https://powcheck.no; github.com/aoageo-eng/powcheck)'}
KEY = os.environ.get('OPEN_METEO_API_KEY', '').strip()
HOST = 'customer-api.open-meteo.com' if KEY else 'api.open-meteo.com'
CHUNK, ENS_CHUNK = 25, 10
BACK_H, AHEAD_H = 168, 336        # timer før og etter T0
FB, PB = AHEAD_H // 12, BACK_H // 12  # antall 12-timersblokker fremover og bakover
FH = [12, 24, 48, 72, 96, 120, 144, 168, 240, 336]  # perioder fremover (som Alpene)
PH = [12, 24, 48, 72, 168]                          # perioder bakover
PAUSE = 0.5 if KEY else 5.0       # pause mellom forespørslene (den åpne serveren tåler 600 kall i minuttet)

# nøkkel, Open-Meteo-modell, navn på siden, navn i Open-Meteos metadata
MODELS = [
    ('metno', 'metno_nordic', 'MET Nordic 1 km', 'metno_nordic_pp'),
    ('ecmwf', 'ecmwf_ifs', 'ECMWF IFS 9 km', 'ecmwf_ifs'),
    ('aifs', 'ecmwf_aifs025_single', 'ECMWF AIFS (KI)', 'ecmwf_aifs025_single'),
    ('gfs', 'gfs_global', 'GFS', 'ncep_gfs013'),
    ('icon', 'icon_global', 'ICON global', 'dwd_icon'),
    ('iconeu', 'icon_eu', 'ICON-EU 7 km', 'dwd_icon_eu'),
    ('gdps', 'gem_global', 'GDPS (Canada)', 'cmc_gem_gdps_15km'),
    ('arpege', 'meteofrance_arpege_europe', 'ARPEGE (Météo-France)', 'meteofrance_arpege_europe'),
    ('ukmo', 'ukmo_global_deterministic_10km', 'UK Met Office 10 km', 'ukmo_global_deterministic_10km'),
    ('knmi', 'knmi_harmonie_arome_europe', 'KNMI HARMONIE 5,5 km', 'knmi_harmonie_arome_europe'),
    ('dmi', 'dmi_harmonie_arome_europe', 'DMI HARMONIE 2 km', 'dmi_harmonie_arome_europe'),
]

# nøkkel, navn, type (alpint = skisenter, topptur = fjellområde for topptur og frikjøring), bredde, lengde,
# høyde modellene regnes for (typisk høyde i skiterrenget, m), område. Samme liste står i norge/index.html.
STEDER = [
    ["seiland", "Seiland", "topptur", 70.43, 23.1, 700, "Finnmark"],
    ["kafjord", "Kåfjord (Olderdalen)", "topptur", 69.58, 20.65, 700, "Troms"],
    ["lyngen", "Lyngsalpene", "topptur", 69.53, 19.98, 700, "Troms"],
    ["kvaloya", "Kvaløya (Tromsø)", "topptur", 69.72, 18.62, 600, "Troms"],
    ["tromso", "Tromsø Alpinpark", "alpint", 69.66, 19.11, 400, "Troms"],
    ["senja", "Senja", "topptur", 69.45, 17.55, 600, "Troms"],
    ["malselv", "Målselv Fjellandsby", "alpint", 69.02, 19.17, 700, "Troms"],
    ["narvik", "Narvikfjellet", "alpint", 68.425, 17.46, 700, "Nordland"],
    ["riksgransen", "Riksgränsen", "alpint", 68.428, 18.128, 800, "Sverige"],
    ["lofoten", "Lofoten (Austvågøya)", "topptur", 68.25, 14.45, 600, "Nordland"],
    ["sulitjelma", "Sulitjelma", "topptur", 67.1, 16.2, 900, "Nordland"],
    ["okstindan", "Okstindan", "topptur", 66.0, 14.2, 1100, "Nordland"],
    ["mofjellet", "Mofjellet (Mo i Rana)", "alpint", 66.33, 14.23, 600, "Nordland"],
    ["kjemsasen", "Kjemsåsen (Mosjøen)", "alpint", 65.848, 13.382, 450, "Nordland"],
    ["kjerringtind", "Kjerringtinden (Hattfjelldal)", "topptur", 65.766, 13.873, 900, "Nordland"],
    ["borgefjell", "Børgefjell (Kvigtinden)", "topptur", 65.226, 13.795, 1100, "Nordland"],
    ["grong", "Grong", "alpint", 64.394, 12.32, 550, "Trøndelag"],
    ["skjaker", "Skjækerfjella (Skjækerhatten)", "topptur", 64.014, 12.482, 800, "Trøndelag"],
    ["levanger", "Levanger (Torsbustaden)", "alpint", 63.686, 11.309, 350, "Trøndelag"],
    ["meraker", "Meråker", "alpint", 63.45, 11.69, 450, "Trøndelag"],
    ["mannfjellet", "Mannfjellet (Meråker)", "topptur", 63.368, 11.615, 700, "Trøndelag"],
    ["are", "Åre", "alpint", 63.415, 13.062, 1000, "Sverige"],
    ["vassfjellet", "Vassfjellet (Trondheim)", "alpint", 63.285, 10.42, 500, "Trøndelag"],
    ["trollheimen", "Trollheimen", "topptur", 62.82, 9.32, 1100, "Trøndelag"],
    ["oppdal", "Oppdal", "alpint", 62.59, 9.63, 1000, "Trøndelag"],
    ["sunndal", "Innerdalen (Sunndalsfjella)", "topptur", 62.7, 8.8, 1000, "Møre og Romsdal"],
    ["romsdal", "Romsdalen (Åndalsnes)", "topptur", 62.5, 7.8, 900, "Møre og Romsdal"],
    ["stranda", "Strandafjellet", "alpint", 62.28, 6.95, 900, "Møre og Romsdal"],
    ["hjorund", "Hjørundfjorden (Sunnmørsalpane)", "topptur", 62.25, 6.55, 900, "Møre og Romsdal"],
    ["bjorli", "Bjorli", "alpint", 62.256, 8.2, 800, "Innlandet"],
    ["strynefj", "Strynefjellet", "topptur", 61.92, 7.3, 1100, "Vestland"],
    ["sognefj", "Sognefjellet", "topptur", 61.56, 7.99, 1300, "Vestland"],
    ["turtagro", "Hurrungane (Turtagrø)", "topptur", 61.5, 7.8, 1100, "Vestland"],
    ["sogndal", "Hodlekve (Sogndal)", "alpint", 61.27, 7.09, 900, "Vestland"],
    ["vikafj", "Vikafjellet", "topptur", 60.96, 6.54, 1000, "Vestland"],
    ["myrkdalen", "Myrkdalen", "alpint", 60.88, 6.48, 900, "Vestland"],
    ["voss", "Voss Resort", "alpint", 60.648, 6.385, 700, "Vestland"],
    ["eikedal", "Eikedalen", "alpint", 60.47, 6.06, 700, "Vestland"],
    ["kvamskog", "Kvamskogen", "alpint", 60.38, 5.93, 600, "Vestland"],
    ["finse", "Finse (Hallingskarvet)", "topptur", 60.602, 7.504, 1300, "Vestland"],
    ["roldal", "Røldal", "alpint", 59.83, 6.85, 1000, "Vestland"],
    ["haukeli", "Haukelifjell", "topptur", 59.82, 7.21, 1100, "Vestland"],
    ["sauda", "Sauda", "alpint", 59.7, 6.47, 800, "Rogaland"],
    ["sirdal", "Sirdal (Ålsheia)", "alpint", 58.95, 6.8, 700, "Agder"],
    ["hovden", "Hovden", "alpint", 59.56, 7.37, 1000, "Agder"],
    ["rauland", "Raulandsfjell", "alpint", 59.715, 8.01, 1000, "Telemark"],
    ["gausta", "Gaustablikk", "alpint", 59.84, 8.63, 1000, "Telemark"],
    ["geilo", "Geilo", "alpint", 60.53, 8.21, 900, "Buskerud"],
    ["hemsedal", "Hemsedal", "alpint", 60.85, 8.49, 1100, "Buskerud"],
    ["norefjell", "Norefjell", "alpint", 60.195, 9.52, 900, "Buskerud"],
    ["oslo", "Oslo Vinterpark (Tryvann)", "alpint", 59.982, 10.668, 450, "Oslo"],
    ["beito", "Beitostølen", "alpint", 61.25, 8.91, 1000, "Innlandet"],
    ["valdresflye", "Valdresflye (Jotunheimen)", "topptur", 61.38, 8.82, 1300, "Innlandet"],
    ["rondane", "Rondane (Høvringen)", "topptur", 61.87, 9.72, 1100, "Innlandet"],
    ["kvitfjell", "Kvitfjell", "alpint", 61.47, 10.13, 800, "Innlandet"],
    ["skeikampen", "Skeikampen", "alpint", 61.32, 10.07, 900, "Innlandet"],
    ["hafjell", "Hafjell", "alpint", 61.25, 10.5, 800, "Innlandet"],
    ["trysil", "Trysil", "alpint", 61.31, 12.21, 800, "Innlandet"]
]

# Rutenett på 25 km over fastlands-Norge (UTM sone 33): bredde, lengde, snitthøyden av terrenget i ruta (m)
GRID = [[58.159,6.916,190],[58.186,7.337,250],[58.21,7.759,200],[58.234,8.181,110],[58.354,6.442,170],[58.382,6.865,340],[58.408,7.289,410],[58.433,7.713,310],[58.457,8.138,290],[58.479,8.564,140],[58.547,5.963,140],[58.576,6.388,440],[58.604,6.813,450],[58.631,7.239,650],[58.656,7.666,450],[58.68,8.094,470],[58.702,8.522,240],[58.723,8.951,150],[58.768,5.905,250],[58.798,6.332,570],[58.826,6.76,630],[58.853,7.189,850],[58.878,7.619,690],[58.902,8.049,610],[58.925,8.48,380],[58.946,8.912,270],[58.966,9.344,140],[59.042,11.514,110],[59.02,6.276,510],[59.048,6.707,890],[59.075,7.139,970],[59.101,7.571,760],[59.125,8.004,690],[59.148,8.438,550],[59.169,8.872,320],[59.189,9.307,180],[59.208,9.743,150],[59.225,10.179,70],[59.254,11.053,50],[59.267,11.491,150],[59.242,6.219,350],[59.271,6.653,850],[59.298,7.087,1050],[59.324,7.522,960],[59.348,7.958,690],[59.371,8.395,480],[59.393,8.832,490],[59.413,9.27,330],[59.431,9.708,430],[59.448,10.147,150],[59.478,11.027,90],[59.491,11.467,170],[59.401,5.291,40],[59.493,6.597,730],[59.52,7.035,1100],[59.546,7.473,1120],[59.571,7.911,850],[59.594,8.351,780],[59.616,8.791,750],[59.636,9.232,390],[59.655,9.673,390],[59.672,10.115,190],[59.702,11.0,170],[59.715,11.444,160],[59.726,11.887,210],[59.655,5.664,180],[59.685,6.102,590],[59.715,6.541,880],[59.742,6.981,1010],[59.769,7.422,1100],[59.794,7.864,1100],[59.817,8.306,1050],[59.839,8.749,820],[59.859,9.193,620],[59.878,9.637,380],[59.896,10.082,300],[59.911,10.528,270],[59.926,10.973,170],[59.939,11.42,220],[59.95,11.866,250],[59.844,5.162,50],[59.907,6.043,610],[59.937,6.485,1040],[59.965,6.927,1230],[59.991,7.371,1250],[60.016,7.816,1230],[60.04,8.261,1220],[60.062,8.707,1000],[60.083,9.154,640],[60.102,9.601,350],[60.119,10.049,250],[60.135,10.497,440],[60.15,10.946,300],[60.163,11.395,180],[60.174,11.845,240],[60.184,12.295,270],[60.159,6.427,980],[60.187,6.873,1280],[60.214,7.319,1300],[60.239,7.767,1240],[60.263,8.215,1180],[60.285,8.664,1050],[60.306,9.114,820],[60.325,9.564,630],[60.343,10.015,450],[60.359,10.466,360],[60.374,10.918,470],[60.387,11.371,350],[60.398,11.823,310],[60.408,12.277,350],[60.286,5.028,60],[60.319,5.473,200],[60.351,5.92,540],[60.409,6.817,990],[60.436,7.266,1060],[60.462,7.717,1260],[60.486,8.168,1110],[60.508,8.62,940],[60.529,9.073,780],[60.549,9.526,790],[60.566,9.98,440],[60.583,10.435,430],[60.598,10.89,470],[60.611,11.345,290],[60.623,11.801,330],[60.633,12.258,340],[60.54,5.408,180],[60.572,5.858,450],[60.603,6.308,650],[60.631,6.76,500],[60.659,7.213,1350],[60.684,7.666,1410],[60.709,8.121,1170],[60.731,8.576,860],[60.752,9.032,900],[60.772,9.488,740],[60.79,9.945,530],[60.807,10.403,450],[60.821,10.861,260],[60.835,11.32,260],[60.847,11.779,340],[60.857,12.238,390],[60.762,5.341,290],[60.794,5.794,510],[60.824,6.248,840],[60.853,6.703,900],[60.881,7.158,1100],[60.907,7.615,1310],[60.931,8.073,1400],[60.954,8.531,1070],[60.976,8.99,870],[60.995,9.449,700],[61.014,9.91,680],[61.03,10.371,520],[61.045,10.832,470],[61.059,11.294,510],[61.071,11.756,430],[61.081,12.219,480],[61.09,12.682,460],[60.983,5.273,360],[61.015,5.729,740],[61.046,6.186,920],[61.076,6.644,950],[61.103,7.103,750],[61.13,7.563,920],[61.154,8.024,1210],[61.177,8.485,1130],[61.199,8.947,880],[61.219,9.41,1030],[61.237,9.874,860],[61.254,10.338,520],[61.269,10.802,880],[61.283,11.268,580],[61.295,11.733,560],[61.305,12.199,560],[61.314,12.665,550],[61.204,5.205,120],[61.237,5.664,410],[61.268,6.124,820],[61.298,6.585,980],[61.326,7.047,850],[61.352,7.51,870],[61.377,7.974,1300],[61.4,8.438,1520],[61.422,8.904,1350],[61.442,9.37,980],[61.461,9.837,840],[61.478,10.304,870],[61.493,10.772,960],[61.507,11.241,500],[61.519,11.71,740],[61.529,12.179,760],[61.425,5.135,370],[61.49,6.06,560],[61.52,6.524,840],[61.548,6.99,1290],[61.575,7.456,1240],[61.6,7.923,1440],[61.623,8.391,1570],[61.645,8.86,1260],[61.665,9.329,820],[61.684,9.799,890],[61.701,10.27,1090],[61.717,10.742,680],[61.731,11.213,680],[61.743,11.686,770],[61.754,12.158,790],[61.646,5.064,340],[61.68,5.529,520],[61.711,5.996,860],[61.742,6.463,670],[61.77,6.932,1350],[61.797,7.401,1310],[61.822,7.872,1330],[61.846,8.343,1230],[61.868,8.815,1110],[61.889,9.288,960],[61.908,9.761,1340],[61.925,10.236,1030],[61.941,10.71,880],[61.955,11.186,770],[61.967,11.661,750],[61.978,12.138,740],[61.867,4.991,250],[61.901,5.46,450],[61.933,5.93,390],[61.963,6.401,620],[61.992,6.873,670],[62.02,7.345,1170],[62.045,7.819,1340],[62.069,8.294,1370],[62.091,8.769,1130],[62.112,9.246,1130],[62.131,9.723,1140],[62.149,10.2,950],[62.164,10.679,690],[62.179,11.157,970],[62.191,11.637,890],[62.202,12.116,920],[62.155,5.863,410],[62.185,6.337,850],[62.214,6.812,800],[62.242,7.289,1050],[62.268,7.766,1190],[62.292,8.244,1120],[62.314,8.723,1320],[62.335,9.203,1530],[62.355,9.683,1270],[62.372,10.165,1110],[62.388,10.646,810],[62.402,11.129,850],[62.415,11.612,830],[62.426,12.095,860],[62.407,6.273,330],[62.464,7.231,810],[62.49,7.712,900],[62.515,8.194,1180],[62.538,8.676,1220],[62.559,9.159,1110],[62.578,9.643,1000],[62.596,10.128,970],[62.612,10.614,1010],[62.626,11.1,940],[62.639,11.586,780],[62.65,12.073,920],[62.738,8.142,710],[62.761,8.628,650],[62.782,9.115,1020],[62.801,9.603,910],[62.819,10.091,650],[62.836,10.58,800],[62.85,11.07,770],[62.863,11.56,840],[62.874,12.051,990],[62.909,7.113,150],[62.935,7.601,210],[62.984,8.579,350],[63.005,9.07,540],[63.025,9.561,490],[63.043,10.054,460],[63.059,10.546,490],[63.074,11.04,530],[63.087,11.534,660],[63.098,12.028,890],[63.183,8.036,90],[63.206,8.53,370],[63.228,9.024,400],[63.248,9.519,430],[63.266,10.015,200],[63.283,10.512,220],[63.298,11.009,300],[63.311,11.507,560],[63.322,12.005,660],[63.406,7.982,20],[63.472,9.477,310],[63.522,10.978,150],[63.535,11.479,440],[63.546,11.981,630],[63.713,9.937,100],[63.73,10.441,280],[63.759,11.451,160],[63.77,11.957,510],[63.954,10.404,290],[63.969,10.913,430],[63.994,11.933,340],[64.004,12.443,610],[64.023,13.977,510],[64.178,10.367,250],[64.193,10.88,300],[64.207,11.394,210],[64.218,11.908,270],[64.228,12.423,330],[64.237,12.938,530],[64.243,13.453,650],[64.248,13.969,670],[64.417,10.847,270],[64.442,11.883,210],[64.453,12.402,380],[64.461,12.921,650],[64.467,13.44,540],[64.472,13.96,540],[64.654,11.335,150],[64.666,11.857,310],[64.677,12.38,270],[64.685,12.904,400],[64.691,13.428,570],[64.864,10.778,40],[64.878,11.304,40],[64.89,11.831,190],[64.901,12.358,370],[64.909,12.886,460],[64.916,13.414,550],[64.92,13.943,660],[65.133,12.868,590],[65.14,13.401,610],[65.145,13.934,930],[65.349,12.314,170],[65.357,12.85,470],[65.364,13.387,510],[65.369,13.925,780],[65.372,14.462,730],[65.582,12.832,550],[65.588,13.374,370],[65.593,13.916,460],[65.596,14.458,730],[65.806,12.813,400],[65.813,13.359,370],[65.817,13.906,510],[65.82,14.453,690],[66.037,13.345,380],[66.042,13.897,570],[66.045,14.448,850],[66.254,12.774,110],[66.261,13.33,230],[66.269,14.443,490],[66.27,15.0,750],[66.485,13.315,390],[66.49,13.877,440],[66.493,14.438,580],[66.494,15.0,690],[66.709,13.3,230],[66.714,13.867,600],[66.717,14.433,800],[66.719,15.0,890],[66.717,15.567,830],[66.939,13.856,310],[66.942,14.428,600],[66.943,15.0,500],[66.942,15.572,610],[67.167,15.0,360],[67.166,15.577,470],[67.163,16.155,960],[67.391,15.0,270],[67.387,16.165,760],[67.614,15.588,370],[67.611,16.176,660],[67.839,15.594,310],[67.835,16.188,600],[68.054,13.202,230],[68.063,15.6,70],[68.054,16.798,820],[68.037,17.996,1090],[68.287,14.394,120],[68.284,16.211,610],[68.278,16.816,420],[68.271,17.421,720],[68.261,18.025,1060],[68.511,15.612,250],[68.508,16.223,210],[68.502,16.834,190],[68.485,18.055,660],[68.441,19.881,660],[68.737,15.0,100],[68.732,16.235,280],[68.719,17.469,400],[68.709,18.086,650],[68.696,18.701,710],[68.682,19.316,930],[68.665,19.93,790],[68.943,17.494,210],[68.932,18.117,390],[68.92,18.739,430],[68.905,19.36,540],[68.888,19.98,690],[68.798,22.448,460],[68.769,23.062,410],[68.739,23.673,460],[68.672,24.891,410],[69.167,17.52,120],[69.156,18.149,260],[69.144,18.777,430],[69.129,19.405,430],[69.111,20.031,600],[69.092,20.656,770],[69.02,22.524,490],[68.991,23.143,390],[68.961,23.761,480],[68.928,24.377,400],[68.892,24.99,360],[69.391,17.546,290],[69.38,18.182,180],[69.367,18.816,330],[69.352,19.45,440],[69.335,20.083,670],[69.315,20.715,870],[69.293,21.345,890],[69.269,21.974,610],[69.242,22.601,470],[69.213,23.227,470],[69.182,23.851,400],[69.149,24.472,380],[69.113,25.092,360],[69.075,25.71,280],[69.604,18.215,350],[69.576,19.497,390],[69.558,20.136,420],[69.538,20.774,790],[69.516,21.411,580],[69.491,22.047,810],[69.464,22.68,610],[69.435,23.312,470],[69.404,23.942,410],[69.37,24.57,360],[69.334,25.196,300],[69.071,28.899,130],[69.815,18.897,240],[69.781,20.191,570],[69.761,20.836,480],[69.739,21.479,750],[69.714,22.121,620],[69.686,22.761,630],[69.657,23.4,480],[69.625,24.036,430],[69.591,24.67,430],[69.554,25.302,310],[69.289,29.041,140],[69.984,20.898,220],[69.961,21.548,470],[69.936,22.197,470],[69.909,22.844,510],[69.879,23.489,270],[69.846,24.132,450],[69.812,24.773,490],[69.775,25.411,300],[69.736,26.047,360],[69.454,29.805,100],[70.246,19.643,160],[70.184,21.619,290],[70.1,23.58,400],[70.068,24.23,410],[70.033,24.877,380],[69.995,25.522,460],[69.956,26.165,540],[69.774,28.707,230],[69.724,29.335,150],[69.67,29.96,130],[69.615,30.581,150],[70.353,23.015,550],[70.322,23.673,380],[70.289,24.33,390],[70.254,24.984,290],[70.216,25.636,360],[70.176,26.285,440],[70.133,26.931,330],[70.089,27.575,190],[70.042,28.215,140],[69.992,28.853,270],[69.941,29.487,210],[70.603,22.435,200],[70.544,23.769,180],[70.51,24.433,340],[70.436,25.752,170],[70.396,26.408,230],[70.353,27.061,310],[70.307,27.711,240],[70.26,28.358,160],[70.21,29.002,190],[70.158,29.642,290],[70.796,23.194,160],[70.695,25.206,280],[70.615,26.534,290],[70.572,27.194,280],[70.526,27.85,340],[70.478,28.504,270],[70.427,29.154,340],[70.374,29.801,360],[70.319,30.444,200],[70.987,23.967,270],[70.952,24.645,180],[70.835,26.663,330],[70.791,27.329,250],[70.744,27.993,260],[70.696,28.653,330],[70.645,29.31,290],[70.591,29.963,250],[70.963,28.139,230]]


def safe(s):
    return str(s).replace(KEY, '***') if KEY else str(s)


def q(dt):
    return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M')


def iso(dt):
    return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def get(url, timeout=120):
    last = None
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code}: {e.read()[:200].decode("utf-8", "replace")}'
            if e.code == 429 and 'minutely' in last.lower():
                time.sleep(65)
                continue
            if e.code not in (500, 502, 503, 504):
                break
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
        time.sleep(10 * (i + 1))
    raise RuntimeError(safe(last))


def last_t0(now):
    """Siste kjøretidspunkt (kl. 07 eller 19 norsk tid) som ikke er i fremtiden, som for Alpene."""
    loc, c = now.astimezone(OSLO), []
    for d in (0, 1):
        day = (loc - timedelta(days=d)).date()
        for hh in (7, 19):
            t = datetime(day.year, day.month, day.day, hh, tzinfo=OSLO).astimezone(UTC)
            if t <= now:
                c.append(t)
    return max(c)


def blocks(by, t0, n, back=False):
    """12-timerssummer. Fremover: blokk i dekker timene etter t0+12i til og med t0+12(i+1). Bakover: blokk j dekker
    timene etter t0-12(j+1) til og med t0-12j (j=0 er den nyeste). None hvis noen av de 12 timene mangler."""
    out = []
    for i in range(n):
        base = t0 - timedelta(hours=12 * (i + 1)) if back else t0 + timedelta(hours=12 * i)
        hrs = [by.get(base + timedelta(hours=h)) for h in range(1, 13)]
        out.append(round(sum(hrs), 1) if all(v is not None for v in hrs) else None)
    if not back:
        while out and out[-1] is None:
            out.pop()
    return out


def sums(b, hours):
    """Summer for periodene i hours fra blokkene; None når en blokk i perioden mangler."""
    out = []
    for hh in hours:
        part = b[:hh // 12]
        out.append(round(sum(part), 1) if len(part) == hh // 12 and all(v is not None for v in part) else None)
    return out


def fetch_chunk(chunk, t0):
    """Én forespørsel for opptil CHUNK punkter. Gir ({nøkkel: {modell: (blokker fremover, blokker bakover)}}, feil)."""
    start, end = t0 - timedelta(hours=BACK_H), t0 + timedelta(hours=AHEAD_H)
    url = (f'https://{HOST}/v1/forecast?latitude=' + ','.join(str(p[1]) for p in chunk)
           + '&longitude=' + ','.join(str(p[2]) for p in chunk)
           + '&elevation=' + ','.join(str(p[3]) for p in chunk)
           + '&hourly=snowfall&models=' + ','.join(m[1] for m in MODELS)
           + f'&start_hour={q(start)}&end_hour={q(end)}&timezone=UTC'
           + (f'&apikey={KEY}' if KEY else ''))
    got = {}
    try:
        d = json.loads(get(url))
        d = d if isinstance(d, list) else [d]
        if len(d) != len(chunk):
            raise RuntimeError(f'fikk {len(d)} svar for {len(chunk)} punkter')
        for p, x in zip(chunk, d):
            h = x['hourly']
            times = [datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) for t in h['time']]
            per = {}
            for k, om, _, _ in MODELS:
                vals = h.get(f'snowfall_{om}')
                if not vals or all(v is None for v in vals):
                    continue
                by = dict(zip(times, vals))
                f, b = blocks(by, t0, FB), blocks(by, t0, PB, back=True)
                if any(v is not None for v in f) or any(v is not None for v in b):
                    per[k] = (f, b)
            got[p[0]] = per
        return got, None
    except Exception as e:
        return {}, safe(f'punkt {chunk[0][0]}–{chunk[-1][0]}: {e}')[:300]


def fetch_points(pts, t0, res):
    """pts: [nøkkel, bredde, lengde, høyde]. Med nøkkelen går fire forespørsler samtidig (kundeserveren tåler det),
    uten nøkkel én om gangen med pause. Gir {nøkkel: {modell: (blokker fremover, blokker bakover)}}."""
    chunks = [pts[i:i + CHUNK] for i in range(0, len(pts), CHUNK)]
    got = {}
    if KEY:
        with ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(lambda c: fetch_chunk(c, t0), chunks))
    else:
        results = []
        for c in chunks:
            results.append(fetch_chunk(c, t0))
            time.sleep(PAUSE)
    for g, err in results:
        got.update(g)
        if err:
            res['errors'].append(err)
    return got


def pctl(xs, f):
    xs = sorted(xs); i = (len(xs) - 1) * f; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 1)


def fetch_ensemble(pts, t0, res):
    """ECMWF-ensemblet (ecmwf_ifs025) for stedene: percentiler og sannsynligheter for periodene i FH, som for Alpene."""
    end = t0 + timedelta(hours=AHEAD_H)
    out = {}
    for i in range(0, len(pts), ENS_CHUNK):
        chunk = pts[i:i + ENS_CHUNK]
        url = ('https://ensemble-api.open-meteo.com/v1/ensemble?latitude=' + ','.join(str(p[1]) for p in chunk)
               + '&longitude=' + ','.join(str(p[2]) for p in chunk)
               + '&elevation=' + ','.join(str(p[3]) for p in chunk)
               + f'&hourly=snowfall&models=ecmwf_ifs025&start_hour={q(t0)}&end_hour={q(end)}&timezone=UTC')
        try:
            d = json.loads(get(url))
            d = d if isinstance(d, list) else [d]
            if len(d) != len(chunk):
                raise RuntimeError(f'fikk {len(d)} svar for {len(chunk)} punkter')
            for p, x in zip(chunk, d):
                h = x['hourly']
                times = [datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) for t in h['time']]
                mem = [blocks(dict(zip(times, h[k])), t0, FB) for k in h if k.startswith('snowfall')]
                if not mem:
                    continue
                e = {'n': len(mem), 'p10': [], 'p50': [], 'p90': [], 'pr10': [], 'pr20': []}
                for hh in FH:
                    xs = [s[0] for s in (sums(b, [hh]) for b in mem) if s[0] is not None]
                    ok = bool(xs) and len(xs) >= 0.8 * len(mem)
                    e['p10'].append(pctl(xs, .1) if ok else None); e['p50'].append(pctl(xs, .5) if ok else None)
                    e['p90'].append(pctl(xs, .9) if ok else None)
                    e['pr10'].append(round(100 * sum(x >= 10 for x in xs) / len(xs)) if ok else None)
                    e['pr20'].append(round(100 * sum(x >= 20 for x in xs) / len(xs)) if ok else None)
                # c: medianen av samlet snø etter hver 12. time, så stedskortet kan vise når snøen kommer
                tot = [[s[0] for s in (sums(b, [12 * (j + 1)]) for b in mem) if s[0] is not None] for j in range(FB)]
                e['c'] = [pctl(xs, .5) if xs and len(xs) >= 0.8 * len(mem) else None for xs in tot]
                # d: 10-, 50- og 90-persentilen for hvert døgn 1–14 for seg (til ensdogn.json og «Meldt mot kom»)
                dg = [[b[2 * j] + b[2 * j + 1] for b in mem if len(b) > 2 * j + 1 and None not in b[2 * j:2 * j + 2]] for j in range(FB // 2)]
                e['d'] = [[pctl(xs, f) if xs and len(xs) >= 0.8 * len(mem) else None for xs in dg] for f in (.1, .5, .9)]
                if e['p50'][0] is not None:
                    out[p[0]] = e
        except Exception as e:
            res['errors'].append(safe(f'ensemble, sted {i + 1}–{i + len(chunk)}: {e}')[:300])
        time.sleep(1.0)
    return out


def load(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def dump(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    out = argv[0]
    now = datetime.now(UTC).replace(microsecond=0)
    t0 = last_t0(now)
    run = t0.strftime('%Y-%m-%dT%H')
    res = {'errors': []}

    place_pts = [[s[0], s[3], s[4], s[5]] for s in STEDER]
    grid_pts = [[f'g{i}', g[0], g[1], g[2]] for i, g in enumerate(GRID)]
    P = fetch_points(place_pts, t0, res)
    G = fetch_points(grid_pts, t0, res)
    E = fetch_ensemble(place_pts, t0, res)
    ens_dogn = {k: v.pop('d') for k, v in E.items()}
    if not P and not G:
        print(json.dumps({'status': 'FEIL: ingen data', 'errors': res['errors']}, ensure_ascii=False))
        return 1

    init = {}
    for k, _, _, meta in MODELS:
        try:
            m = json.loads(get(f'https://api.open-meteo.com/data/{meta}/static/meta.json', timeout=30))
            init[k] = datetime.fromtimestamp(m['last_run_initialisation_time'], UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        except Exception:
            init[k] = None

    places = {}
    for s in STEDER:
        per = P.get(s[0]) or {}
        places[s[0]] = {'b': {m: v[0] for m, v in per.items()}, 'pb': {m: v[1] for m, v in per.items()}}
        if s[0] in E:
            places[s[0]]['eps'] = E[s[0]]
    # Fylling: samme kjøretidspunkt er alt publisert, og det er mer enn to timer siden (jobben «Fyll», ca. kl. 11 og 23). Da
    # står arkivet og `published` urørt, så etterprøvingen og e-postvarslene følger de faste oppdateringene kl. 07:30 og 19:05.
    forrige = load(os.path.join(out, 'version.json'), {})
    fyll = forrige.get('run') == run and now - t0 > timedelta(hours=2)
    if fyll and res['errors']:
        print(json.dumps({'status': 'ikke fylt: hentingen var ufullstendig, og tallene som ligger der blir stående', 'errors': res['errors'][:8]}, ensure_ascii=False))
        return 0
    latest = {'updated': iso(now), 'run': run, 't0': iso(t0), 'api': 'kunde' if KEY else 'gratis',
              'fh': FH, 'ph': PH, 'models': [[k, lab] for k, _, lab, _ in MODELS], 'init': init,
              'places': places, 'errors': res['errors'],
              'counts': {'steder': f'{len(P)}/{len(STEDER)}', 'rutenett': f'{len(G)}/{len(GRID)}', 'ensemble': f'{len(E)}/{len(STEDER)}'}}
    # Fremover har rutenettet alle halvdøgnene, så slideren på siden kan velge hvilken som helst periode. For at filen skal være liten, står
    # økningen fra forrige halvdøgn i hele mm (tideler av en cm). Lagt sammen gir de nøyaktig summene avrundet til 0,1 cm.
    gh = list(range(12, AHEAD_H + 1, 12))
    fd, p = {}, {}
    for k, *_ in MODELS:
        fv = [sums(G[g[0]][k][0], gh) if k in G.get(g[0], {}) else [None] * len(gh) for g in grid_pts]
        pv = [sums(G[g[0]][k][1], PH) if k in G.get(g[0], {}) else [None] * len(PH) for g in grid_pts]
        if any(v is not None for row in fv + pv for v in row):
            mm = [[None if v is None else round(v * 10) for v in row] for row in fv]
            fd[k] = [[None if row[i] is None else row[i] - (row[i - 1] if i else 0) for row in mm] for i in range(len(gh))]
            p[k] = [[row[i] for row in pv] for i in range(len(PH))]
    grid = {'run': run, 't0': iso(t0), 'fh': gh, 'ph': PH, 'step_km': 25,
            'pts': [g[:3] for g in GRID], 'fd': fd, 'p': p}

    # Arkiv: døgnsummer dag 1–5 fra T0 per sted og modell, ensemblemedianen og modellert snø siste døgn før T0
    month = t0.astimezone(OSLO).strftime('%Y-%m')
    apath = os.path.join(out, 'arkiv', f'{month}.json')
    arch = load(apath, {'runs': {}})
    rec = {}
    for s in STEDER:
        per = P.get(s[0]) or {}
        r = {}
        for m, (fb, pb) in per.items():
            days = [None if any(v is None for v in fb[2 * d:2 * d + 2]) or len(fb) < 2 * d + 2 else round(fb[2 * d] + fb[2 * d + 1], 1) for d in range(5)]
            past = None if len(pb) < 2 or pb[0] is None or pb[1] is None else round(pb[0] + pb[1], 1)
            r[m] = days + [past]
        if r:
            rec[s[0]] = r
    if not (fyll and run in arch['runs']):
        arch['runs'][run] = {'t0': iso(t0), 'm': rec, 'e': {k: (v['p50'][1] if v.get('p50') else None) for k, v in E.items()}}

    if not fyll:  # ensemblet per døgn fra den faste kjøringen, til databasen bak «Meldt mot kom» (tools/norge_fasit.py)
        dump(os.path.join(out, 'ensdogn.json'), {'t0': iso(t0), 'd': ens_dogn})
    dump(os.path.join(out, 'latest.json'), latest)
    dump(os.path.join(out, 'grid.json'), grid)
    dump(apath, arch)
    dump(os.path.join(out, 'version.json'), {**forrige, 'fylt': iso(now)} if fyll else {'published': iso(now), 'run': run})
    status = 'ok' if not res['errors'] else 'delvis'
    print(json.dumps({'status': status, 'run': run, 'api': latest['api'], **latest['counts'], 'errors': res['errors'][:8]}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
