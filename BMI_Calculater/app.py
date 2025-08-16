from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib
import os

app = Flask(__name__)
CORS(app)

# Global variables for model and scaler
model = None
scaler = None
model_accuracy = None

def get_bmi_class(bmi):
    """Standard BMI classification"""
    if bmi < 18.5:
        return 'Underweight'
    elif bmi < 25:
        return 'Normal Weight'
    elif bmi < 30:
        return 'Overweight'
    elif bmi < 35:
        return 'Obese Class 1'
    elif bmi < 40:
        return 'Obese Class 2'
    else:
        return 'Obese Class 3'

def train_model():
    """Train the BMI prediction model"""
    global model, scaler, model_accuracy
    
    try:
        # Load data (you'll need to place bmi.csv in the same directory)
        df = pd.read_csv('bmi.csv')
        
        # Prepare features and target
        X = df[['Age', 'Height', 'Weight']]
        y = df['BmiClass']
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        # Scale features
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        # Train model
        model = RandomForestClassifier(random_state=42, n_estimators=100)
        model.fit(X_train_scaled, y_train)
        
        # Calculate accuracy
        model_accuracy = model.score(X_test_scaled, y_test)
        
        # Save model and scaler
        joblib.dump(model, 'bmi_model.joblib')
        joblib.dump(scaler, 'bmi_scaler.joblib')
        
        print(f"Model trained successfully! Accuracy: {model_accuracy:.4f}")
        return True
        
    except Exception as e:
        print(f"Error training model: {str(e)}")
        return False

def load_model():
    """Load pre-trained model and scaler"""
    global model, scaler, model_accuracy
    
    try:
        if os.path.exists('bmi_model.joblib') and os.path.exists('bmi_scaler.joblib'):
            model = joblib.load('bmi_model.joblib')
            scaler = joblib.load('bmi_scaler.joblib')
            model_accuracy = 0.9262  # From your notebook results
            print("Model loaded successfully!")
            return True
        else:
            return train_model()
    except Exception as e:
        print(f"Error loading model: {str(e)}")
        return train_model()

@app.route('/')
def home():
    return jsonify({
        "message": "BMI Prediction API",
        "version": "1.0",
        "status": "active",
        "model_accuracy": model_accuracy
    })

@app.route('/health')
def health_check():
    return jsonify({
        "status": "healthy",
        "model_loaded": model is not None,
        "scaler_loaded": scaler is not None
    })

@app.route('/predict', methods=['POST'])
def predict_bmi():
    try:
        # Get input data
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        # Validate required fields
        required_fields = ['age', 'height', 'weight']
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing field: {field}"}), 400
        
        # Extract values
        age = float(data['age'])
        height = float(data['height'])  # in meters
        weight = float(data['weight'])  # in kg
        
        # Validate ranges
        if not (0 < age <= 120):
            return jsonify({"error": "Age must be between 1 and 120"}), 400
        if not (0.5 <= height <= 2.5):
            return jsonify({"error": "Height must be between 0.5 and 2.5 meters"}), 400
        if not (10 <= weight <= 500):
            return jsonify({"error": "Weight must be between 10 and 500 kg"}), 400
        
        # Calculate actual BMI
        actual_bmi = weight / (height ** 2)
        actual_class = get_bmi_class(actual_bmi)
        
        # Prepare input for model
        input_data = np.array([[age, height, weight]])
        input_scaled = scaler.transform(input_data)
        
        # Make prediction
        predicted_class = model.predict(input_scaled)[0]
        confidence_scores = model.predict_proba(input_scaled)[0]
        class_names = model.classes_
        
        # Create confidence dictionary
        confidence_dict = {}
        for i, class_name in enumerate(class_names):
            confidence_dict[class_name] = float(confidence_scores[i])
        
        # Get top 3 predictions
        top_predictions = sorted(confidence_dict.items(), 
                               key=lambda x: x[1], reverse=True)[:3]
        
        return jsonify({
            "success": True,
            "input": {
                "age": age,
                "height": height,
                "weight": weight
            },
            "calculated_bmi": round(actual_bmi, 2),
            "actual_class": actual_class,
            "predicted_class": predicted_class,
            "confidence": round(confidence_dict[predicted_class] * 100, 2),
            "all_probabilities": {k: round(v * 100, 2) for k, v in confidence_dict.items()},
            "top_predictions": [(class_name, round(prob * 100, 2)) 
                              for class_name, prob in top_predictions],
            "model_accuracy": round(model_accuracy * 100, 2)
        })
        
    except ValueError as e:
        return jsonify({"error": f"Invalid input values: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500

@app.route('/model-info')
def model_info():
    return jsonify({
        "model_type": "Random Forest Classifier",
        "features": ["Age", "Height", "Weight"],
        "classes": model.classes_.tolist() if model else [],
        "accuracy": round(model_accuracy * 100, 2) if model_accuracy else None,
        "training_info": {
            "algorithm": "Random Forest",
            "n_estimators": 100,
            "test_accuracy": "92.62%",
            "cross_validation": "92.06% (+/- 2.29%)"
        }
    })

# Initialize model on startup
if __name__ == '__main__':
    print("Initializing BMI Prediction API...")
    
    if load_model():
        print("Starting Flask server...")
        app.run(debug=True, host='0.0.0.0', port=5000)
    else:
        print("Failed to load/train model. Please ensure bmi.csv is available.")