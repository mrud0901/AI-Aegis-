import pandas as pd
# I am assuming tensorflow is installed, but not including its code.
# from tensorflow.keras.models import load_model 
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
import os
from dotenv import load_dotenv

load_dotenv()
# --- Placeholder function from your code ---
def predict_risk_placeholder(df):
    """
    Placeholder for Member 1's prediction function.
    """
    if 'rainfall' in df.columns and df['rainfall'].mean() > 50:
        return 0.8  # High risk
    else:
        return 0.3  # Low risk

# --- MODIFIED Diagnostic Twilio Alert Function ---
def send_sms_alert(risk_score, message):
    """Sends an SMS alert using Twilio with diagnostic checkpoints."""
    print("DEBUG: Checkpoint 1 - Entered the send_sms_alert function.")
    
    # --- IMPORTANT: Your credentials ---
    account_sid = os.getenv("your_account_sid")
    auth_token = os.getenv("your_auth_token")
    
    # --- THIS IS THE MOST IMPORTANT FIX ---
    # The 'from_' number MUST be the number from your Twilio Dashboard.
    # It cannot be a personal mobile number. I have put a placeholder below.
    
    twilio_phone_number = os.getenv("your_twilio_phone_number") # <-- REPLACE WITH YOUR REAL TWILIO NUMBER
    
    # This is your personal number to receive the alert. It looks correct.
    recipient_phone_number = os.getenv("twilio_recipient_phone_number")

    print(f"DEBUG: Checkpoint 2 - Credentials are set. Attempting to create Twilio client.")

    try:
        client = Client(account_sid, auth_token)
        print("DEBUG: Checkpoint 3 - Twilio client created. Attempting to send message.")
        
        sms = client.messages.create(
            body=f"DISASTER ALERT! Risk Level: {risk_score*100:.0f}%. {message}",
            from_=twilio_phone_number,
            to=recipient_phone_number
        )
        
        print(f"Alert SMS sent successfully! SID: {sms.sid}")
        return True

    except TwilioRestException as e:
        print("\n--- !!! AN ERROR WAS CAUGHT !!! ---")
        print(f"The exact error is: {e}")
        print("-----------------------------------\n")
        return False

# --- Main function from your code ---
def run_inference_and_alert(csv_filepath):
    """
    Main function that Member 3's dashboard will call.
    """
    try:
        data_df = pd.read_csv(csv_filepath)
    except FileNotFoundError:
        return "Error: File not found.", 0.0

    risk_probability = predict_risk_placeholder(data_df) 
    alert_message = f"Risk score is {risk_probability:.2f}. Conditions are safe."
    
    if risk_probability > 0.6:
        alert_message = "High risk of flood/cyclone detected. Take necessary precautions."
        send_sms_alert(risk_probability, alert_message)
    
    print(alert_message)
    return alert_message, risk_probability

# --- Main execution block ---
if __name__ == '__main__':
    # You will need to create these two CSV files for the code to run.
    # Creating dummy dataframes to simulate the files.
    safe_data = {'rainfall': [10, 20]}
    pd.DataFrame(safe_data).to_csv('safe_data.csv', index=False)
    
    danger_data = {'rainfall': [60, 80]}
    pd.DataFrame(danger_data).to_csv('danger_data.csv', index=False)

    print("--- Testing with safe data ---")
    run_inference_and_alert('safe_data.csv')

    print("\n--- Testing with high-risk data ---")
    run_inference_and_alert('danger_data.csv')