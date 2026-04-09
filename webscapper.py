import requests # http requests 
import pandas as pd # to store data in csv files
from bs4 import BeautifulSoup # to parse html
from geopy.geocoders import Nominatim # to get latitude and longitude of any city
import folium
from folium import plugins


# to search the location of crime
def search_loc(search_link):
    """
    Searches the news article link for the location (city) information.
    """
    try:
        r1 = requests.get(search_link, timeout=10) # Added timeout
        r1.raise_for_status() # Check for bad status codes
        soup = BeautifulSoup(r1.content, 'html.parser')
        
        # Look for the 'byline' div which usually contains location metadata
        # NOTE: This scraping logic is highly dependent on the India Today HTML structure.
        table = soup.find('div', attrs={'class': 'byline'})
        
        if table:
            # Look for the <dt> tag inside the byline
            dt_tag = table.find('dt')
            if dt_tag and dt_tag.next_sibling:
                # Get the text content of the next sibling, which is the location name
                location_text = str(dt_tag.next_sibling).strip()
                # Clean up any residual HTML or unwanted characters
                return location_text.split('<')[0].strip()
            
        return None # Return None if the required elements are not found
    
    except requests.RequestException as e:
        print(f"Request Error in search_loc for {search_link}: {e}")
        return None
    except Exception as e:
        print(f"Parsing Error in search_loc: {e}")
        return None

# to find latitude and longitude of city
def search_latitude_longitude(city):
    """
    Uses GeoPy to find the coordinates for a given city name in India.
    """
    try:
        if city and len(city) > 1:
            # Use a valid user agent for GeoPy requests
            geolocator = Nominatim(user_agent="crime-data-analytics-app") 
            cityname = city + ",India"
            location = geolocator.geocode(cityname, timeout=10)
            
            if location:
                return (location.latitude, location.longitude)
            else:
                return None
        else:
            return None
        
    except Exception as e:
        print(f"Geocoding Error for {city}: {e}")
        return None


def webscrappingfun():
    
    # --------------------------------------------------------------------------
    # 1. READ EXISTING DATA SAFELY (Handle missing or empty CSV file)
    # --------------------------------------------------------------------------
    csv_path = 'static/assets/data/webscrappeddata.csv'
    try:
        df1 = pd.read_csv(csv_path) 
    except (FileNotFoundError, pd.errors.EmptyDataError):
        # Create an empty DataFrame with expected columns if file is missing/empty
        df1 = pd.DataFrame(columns=['news', 'link', 'city', 'lat'])
    
    # Ensure all required columns exist in the DataFrame for safety
    for col in ['news', 'link', 'city', 'lat']:
        if col not in df1.columns:
            df1[col] = None
    
    linkarr = df1['link'].tolist()
    flag = 0
    result = [] # List to hold data scraped in the current run

    # --------------------------------------------------------------------------
    # 2. PERFORM WEB SCRAPING
    # --------------------------------------------------------------------------
    for page in range(2): # Scraping only the first two pages (page=0 and page=1)
        
        search_string = "https://www.indiatoday.in/crime?page=" + str(page)
        print("\n", "--------- Page:", page, ":", search_string, "\n")
        
        try:
            r = requests.get(search_string, timeout=10)
            r.raise_for_status()
            soup = BeautifulSoup(r.content, 'html.parser')
            # Find all article containers
            table = soup.find_all('div', attrs={'class': 'detail'})
        except requests.RequestException as e:
            print(f"Failed to fetch page {page}: {e}")
            break
        
        for item in table:
            tup = []
            
            # Use Beautiful Soup methods to safely extract link and heading
            a_tag = item.find('a', href=True)
            
            if a_tag is None:
                continue # Skip if no link tag is found
            
            search_link = "https://www.indiatoday.in" + a_tag['href']
            news_heading = a_tag.get_text(strip=True)
            
            tup.append(news_heading)

            # Check for duplicates
            if search_link in linkarr:
                print("Already have latest data (duplicate found). Stopping.")
                flag = 1
                break
            else:
                tup.append(search_link)
                linkarr.append(search_link)
                print("Link:", search_link)
                
                city = None
                if "video" not in search_link:
                    city = search_loc(search_link)
                
                print("City Extracted:", city)

                if city:
                    tup.append(city)
                    coords = search_latitude_longitude(city)
                    if coords:
                        tup.append(coords)
                        print("Coordinates:", coords, "\n\n")
                        result.append(tup)
                    else:
                        # Append partial data and let subsequent dropna handle it
                        tup.append(None) # city is present
                        tup.append(None) # coords are missing
                        # Must ensure tup has 4 elements if city is not None: news, link, city, lat
                        if len(tup) == 4:
                            result.append(tup)
                # If city is None, the tuple is incomplete and is not appended to result
                
        if flag == 1:
            break

    # --------------------------------------------------------------------------
    # 3. COMBINE DATA AND SAVE (Fix for .append() error)
    # --------------------------------------------------------------------------
    # Create new DataFrame from scraped results
    df = pd.DataFrame(result, columns=['news', 'link', 'city', 'lat'])

    # FIX: Use pd.concat() to combine the existing data (df1) and the new data (df)
    df1 = pd.concat([df1, df], ignore_index=True)
    
    # Remove rows where coordinates (lat) are missing
    df1 = df1.dropna(subset=['lat']) 
    
    # Save the combined, cleaned DataFrame
    df1.to_csv(csv_path, index=False, encoding='utf-8')
    
    # --------------------------------------------------------------------------
    # 4. HEATMAP GENERATION
    # --------------------------------------------------------------------------
    mydata = df1
    
    # Safely extract and process coordinates from the 'lat' column
    data = []
    
    for item in mydata["lat"].astype(str).tolist():
        try:
            # Convert string representation of tuple "(lat, lon)" to float pair
            cleaned_item = item.strip('() ')
            lat_str, lon_str = cleaned_item.split(', ')
            lat = float(lat_str)
            lon = float(lon_str)
            data.append([lat, lon])
        except Exception:
            # Skip invalid coordinate strings
            continue

    # Map set to India 
    heatmap_map = folium.Map(location=[20.5937, 78.9629], zoom_start=4.5) 

    if data:
        hm = plugins.HeatMap(data)
        heatmap_map.add_child(hm)

    heatmap_map.save("static/assets/heatmap_final.html")

    print("*******Done*******")