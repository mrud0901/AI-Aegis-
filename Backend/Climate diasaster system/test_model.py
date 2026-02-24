import joblib

# load one model just to verify it works
model = joblib.load("models/cyclone_model.pkl")

print(" Model loaded successfully!")
print("Model type:", type(model))
