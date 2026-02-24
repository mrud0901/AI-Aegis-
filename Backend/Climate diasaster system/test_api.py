import requests
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("your_API_KEY")  # replace with your valid key
city = "Goa"
url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"

response = requests.get(url)
data = response.json()

if response.status_code == 200:
    print(f"Connected successfully! Live weather for {city}:")
    print(f"Temperature: {data['main']['temp']}°C")
    print(f"Humidity: {data['main']['humidity']}%")
    print(f"Wind Speed: {data['wind']['speed']} m/s")
else:
    print("Error:", data)
