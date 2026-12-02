import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
MODELS_DIR = os.path.join(BASE_DIR, "saved_models")
DB_PATH = os.path.join(BASE_DIR, "aquapredict.db")

IMD_RAINFALL_CSV = os.path.join(DATA_DIR, "imd_rainfall_1901_2015.csv")
CGWB_GROUNDWATER_CSV = os.path.join(DATA_DIR, "cgwb_groundwater.csv")
IMD_TEMP_CSV = os.path.join(DATA_DIR, "imd_temp_1901_2017.csv")
INDIA_MODERN_GEOJSON = os.path.join(DATA_DIR, "india_modern.geojson")
INDIA_STATES_GEOJSON = os.path.join(DATA_DIR, "india_states.geojson")
INDIA_STATES_SIMPLIFIED = os.path.join(DATA_DIR, "india_states_simplified.json")

os.makedirs(MODELS_DIR, exist_ok=True)

# Mapping from CGWB 2-letter state codes to canonical Indian State names
CGWB_STATE_MAP = {
    "AP": "Andhra Pradesh",
    "AR": "Arunachal Pradesh",
    "AS": "Assam",
    "BR": "Bihar",
    "CG": "Chhattisgarh",
    "DL": "Delhi",
    "GA": "Goa",
    "GJ": "Gujarat",
    "HP": "Himachal Pradesh",
    "HR": "Haryana",
    "JH": "Jharkhand",
    "JK": "Jammu and Kashmir",
    "KA": "Karnataka",
    "KL": "Kerala",
    "ML": "Meghalaya",
    "MN": "Manipur",
    "MP": "Madhya Pradesh",
    "MS": "Maharashtra",
    "MZ": "Mizoram",
    "NL": "Nagaland",
    "OD": "Odisha",
    "PB": "Punjab",
    "RJ": "Rajasthan",
    "SK": "Sikkim",
    "TG": "Telangana",
    "TN": "Tamil Nadu",
    "TR": "Tripura",
    "UK": "Uttarakhand",
    "UP": "Uttar Pradesh",
    "WB": "West Bengal",
}

# Canonical State -> Primary IMD Meteorological Subdivision(s)
STATE_TO_IMD_SUBDIVISION = {
    "Andhra Pradesh": ["COASTAL ANDHRA PRADESH", "RAYALSEEMA"],
    "Arunachal Pradesh": ["ARUNACHAL PRADESH"],
    "Assam": ["ASSAM & MEGHALAYA"],
    "Bihar": ["BIHAR"],
    "Chhattisgarh": ["CHHATTISGARH"],
    "Delhi": ["HARYANA DELHI & CHANDIGARH"],
    "Goa": ["KONKAN & GOA"],
    "Gujarat": ["GUJARAT REGION", "SAURASHTRA & KUTCH"],
    "Haryana": ["HARYANA DELHI & CHANDIGARH"],
    "Himachal Pradesh": ["HIMACHAL PRADESH"],
    "Jammu and Kashmir": ["JAMMU & KASHMIR"],
    "Ladakh": ["JAMMU & KASHMIR"],
    "Jharkhand": ["JHARKHAND"],
    "Karnataka": ["COASTAL KARNATAKA", "NORTH INTERIOR KARNATAKA", "SOUTH INTERIOR KARNATAKA"],
    "Kerala": ["KERALA"],
    "Madhya Pradesh": ["EAST MADHYA PRADESH", "WEST MADHYA PRADESH"],
    "Maharashtra": ["MADHYA MAHARASHTRA", "MATATHWADA", "VIDARBHA", "KONKAN & GOA"],
    "Manipur": ["NAGA MANI MIZO TRIPURA"],
    "Meghalaya": ["ASSAM & MEGHALAYA"],
    "Mizoram": ["NAGA MANI MIZO TRIPURA"],
    "Nagaland": ["NAGA MANI MIZO TRIPURA"],
    "Odisha": ["ORISSA"],
    "Punjab": ["PUNJAB"],
    "Rajasthan": ["EAST RAJASTHAN", "WEST RAJASTHAN"],
    "Sikkim": ["SUB HIMALAYAN WEST BENGAL & SIKKIM"],
    "Tamil Nadu": ["TAMIL NADU"],
    "Telangana": ["TELANGANA"],
    "Tripura": ["NAGA MANI MIZO TRIPURA"],
    "Uttar Pradesh": ["EAST UTTAR PRADESH", "WEST UTTAR PRADESH"],
    "Uttarakhand": ["UTTARAKHAND"],
    "West Bengal": ["GANGETIC WEST BENGAL", "SUB HIMALAYAN WEST BENGAL & SIKKIM"],
}

# Regional climatic & demographic baseline metadata (calibrated to IMD/CWC/Census)
# (temp_offset_c, seasonal_amp_c, base_reservoir_pct, base_district_pop_lakhs, per_capita_demand_lpd)
STATE_CLIMATE_PROFILE = {
    "Andhra Pradesh": (2.8, 5.5, 52.0, 38.0, 145.0),
    "Arunachal Pradesh": (-4.5, 5.0, 74.0, 2.5, 110.0),
    "Assam": (-0.8, 4.8, 76.0, 14.0, 115.0),
    "Bihar": (1.2, 7.2, 58.0, 32.0, 125.0),
    "Chhattisgarh": (1.8, 6.8, 60.0, 18.0, 130.0),
    "Delhi": (1.5, 9.8, 42.0, 185.0, 225.0),
    "Goa": (2.2, 2.8, 72.0, 8.0, 165.0),
    "Gujarat": (3.0, 6.5, 48.0, 26.0, 155.0),
    "Haryana": (1.2, 9.5, 44.0, 16.0, 195.0),
    "Himachal Pradesh": (-7.5, 7.2, 68.0, 6.5, 130.0),
    "Jammu and Kashmir": (-8.5, 8.5, 66.0, 8.5, 135.0),
    "Ladakh": (-13.0, 10.5, 54.0, 1.8, 110.0),
    "Jharkhand": (1.0, 6.8, 55.0, 18.0, 125.0),
    "Karnataka": (1.4, 4.2, 54.0, 24.0, 150.0),
    "Kerala": (2.4, 2.2, 68.0, 26.0, 140.0),
    "Madhya Pradesh": (1.8, 7.8, 54.0, 18.0, 140.0),
    "Maharashtra": (2.2, 5.8, 50.0, 36.0, 165.0),
    "Manipur": (-2.5, 4.5, 72.0, 6.0, 115.0),
    "Meghalaya": (-3.5, 4.2, 78.0, 5.0, 110.0),
    "Mizoram": (-2.0, 4.0, 74.0, 2.5, 110.0),
    "Nagaland": (-2.8, 4.5, 70.0, 4.0, 110.0),
    "Odisha": (2.2, 5.8, 62.0, 18.0, 130.0),
    "Punjab": (0.8, 9.6, 52.0, 17.0, 215.0),
    "Rajasthan": (3.4, 9.2, 34.0, 24.0, 150.0),
    "Sikkim": (-7.0, 5.5, 75.0, 2.0, 115.0),
    "Tamil Nadu": (3.6, 3.8, 44.0, 28.0, 155.0),
    "Telangana": (3.0, 6.2, 48.0, 30.0, 150.0),
    "Tripura": (0.4, 4.8, 72.0, 9.5, 120.0),
    "Uttar Pradesh": (1.4, 8.8, 52.0, 34.0, 160.0),
    "Uttarakhand": (-5.0, 7.5, 68.0, 9.0, 135.0),
    "West Bengal": (1.8, 5.6, 62.0, 42.0, 140.0),
}

# Supplementary districts for IMD-covered states absent or sparse in CGWB wide file
SUPPLEMENTARY_DISTRICTS = {
    "Assam": [
        ("Kamrup Metropolitan", 26.1445, 91.7362, 3.2),
        ("Dibrugarh", 27.4728, 94.9120, 2.8),
        ("Silchar (Cachar)", 24.8333, 92.7789, 3.0),
        ("Jorhat", 26.7509, 94.2037, 2.9),
    ],
    "Delhi": [
        ("New Delhi", 28.6139, 77.2090, 14.5),
        ("South Delhi", 28.5245, 77.2066, 17.8),
        ("North West Delhi", 28.7400, 77.0800, 12.2),
    ],
    "Goa": [
        ("North Goa", 15.5400, 73.8300, 4.1),
        ("South Goa", 15.2200, 74.0800, 3.8),
    ],
    "Mizoram": [
        ("Aizawl", 23.7271, 92.7176, 3.4),
        ("Lunglei", 22.8884, 92.7347, 3.1),
    ],
    "Sikkim": [
        ("East Sikkim (Gangtok)", 27.3314, 88.6138, 2.6),
        ("South Sikkim (Namchi)", 27.1670, 88.3639, 2.9),
    ],
    "Uttarakhand": [
        ("Dehradun", 30.3165, 78.0322, 7.2),
        ("Haridwar", 29.9457, 78.1642, 8.5),
        ("Nainital", 29.3919, 79.4542, 5.8),
        ("Udham Singh Nagar", 28.9800, 79.4000, 9.1),
    ],
    "Ladakh": [
        ("Leh", 34.1526, 77.5771, 11.4),
        ("Kargil", 34.5539, 76.1349, 10.6),
    ],
}

RISK_LABELS = ["Low", "Moderate", "High", "Critical"]

MONTH_NAMES = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
]
