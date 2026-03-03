import requests
import math

def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2) * math.sin(dlat/2) + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2) * math.sin(dlon/2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def suggest_hospitals(latitude: float = None, longitude: float = None) -> list:
    """
    Suggests nearby hospitals based on given coordinates using OpenStreetMap Overpass API.
    """
    if latitude is None or longitude is None:
        return [
            {"name": "City General Hospital (Mock)", "distance": "2.5 km", "emergency": True},
            {"name": "Mercy Clinic (Mock)", "distance": "5.0 km", "emergency": False}
        ]
        
    radius = 5000
    overpass_url = "http://overpass-api.de/api/interpreter"
    overpass_query = f"""
    [out:json];
    (
      node["amenity"="hospital"](around:{radius},{latitude},{longitude});
      way["amenity"="hospital"](around:{radius},{latitude},{longitude});
      relation["amenity"="hospital"](around:{radius},{latitude},{longitude});
    );
    out center;
    """
    
    try:
        response = requests.get(overpass_url, params={'data': overpass_query}, timeout=10)
        data = response.json()
        
        hospitals = []
        for element in data.get("elements", []):
            name = element.get("tags", {}).get("name")
            if not name:
                continue
            
            lat = element.get("lat") or element.get("center", {}).get("lat")
            lon = element.get("lon") or element.get("center", {}).get("lon")
            distance_str = "? km"
            dist_val = 999
            if lat and lon:
                dist_val = haversine(latitude, longitude, lat, lon)
                distance_str = f"{dist_val:.1f} km"
                
            hospitals.append({
                "name": name, 
                "distance": distance_str, 
                "dist_val": dist_val,
                "emergency": True
            })
            
        hospitals = sorted(hospitals, key=lambda x: x["dist_val"])
        if not hospitals:
            return [{"name": "No hospitals found within 5km.", "distance": "", "emergency": False}]
            
        return [{"name": h["name"], "distance": h["distance"], "emergency": h["emergency"]} for h in hospitals[:3]]
    except Exception as e:
        print(f"Error fetching hospitals: {e}")
        return [
            {"name": "Nearest Hospital (API Error)", "distance": "Unknown", "emergency": True}
        ]
