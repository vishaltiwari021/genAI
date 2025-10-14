from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib
import os
import requests

app = Flask(__name__)
CORS(app)

# --- NEW: Hugging Face API Configuration ---
# Using a general conversational model. No API key needed for many free models.
HF_API_URL = "https://api-inference.huggingface.co/models/facebook/blenderbot-400M-distill"
# For models that require authentication, you would use:
#HF_API_TOKEN = ""  
#headers = {"Authorization": f"Bearer {HF_API_TOKEN}"}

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
        if not os.path.exists('bmi.csv'):
            print("Error: bmi.csv not found!")
            return False
            
        df = pd.read_csv('bmi.csv')
        
        required_columns = ['Age', 'Height', 'Weight', 'BmiClass']
        if not all(col in df.columns for col in required_columns):
            print(f"Error: CSV must contain columns: {required_columns}")
            return False
        
        X = df[['Age', 'Height', 'Weight']]
        y = df['BmiClass']
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        model = RandomForestClassifier(random_state=42, n_estimators=100)
        model.fit(X_train_scaled, y_train)
        
        model_accuracy = model.score(X_test_scaled, y_test)
        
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
            
            try:
                if os.path.exists('bmi.csv'):
                    df = pd.read_csv('bmi.csv')
                    X = df[['Age', 'Height', 'Weight']]
                    y = df['BmiClass']
                    X_scaled = scaler.transform(X)
                    model_accuracy = model.score(X_scaled, y)
                else:
                    model_accuracy = 0.9262
            except:
                model_accuracy = 0.9262
                
            print("Model loaded successfully!")
            return True
        else:
            print("Pre-trained model not found. Training new model...")
            return train_model()
    except Exception as e:
        print(f"Error loading model: {str(e)}")
        return train_model()

# --- NEW: Helper function to query Hugging Face ---
def ask_huggingface(payload):
    """Queries the Hugging Face Inference API."""
    try:
        # We don't need headers if the model is public and doesn't require a token
        response = requests.post(HF_API_URL, headers=headers, json=payload)
        
        if response.status_code == 200:
            # The actual reply is often in a specific key, e.g., 'generated_text'
            return response.json().get("generated_text", "Sorry, I couldn't generate a response.")
        else:
            # Provide more detailed error feedback
            error_details = response.json().get('error', 'Unknown API error')
            print(f"HuggingFace API Error: Status {response.status_code}, Details: {error_details}")
            if "is currently loading" in error_details:
                return "The AI model is warming up. Please try again in a moment."
            return f"Sorry, there was an issue with the AI service ({response.status_code})."
            
    except requests.exceptions.RequestException as e:
        print(f"Network error while contacting HuggingFace: {e}")
        return "I'm having trouble connecting to my brain. Please check the network."

@app.route('/')
def home():
    """Home endpoint"""
    return jsonify({
        "message": "BMI Prediction API",
        "version": "1.0",
        "status": "active",
        "model_accuracy": round(model_accuracy * 100, 2) if model_accuracy else None,
        "endpoints": {
            "/predict": "POST - Predict BMI class",
            "/chatbot": "POST - Chat with AI assistant", # <-- ADDED
            "/model-info": "GET - Get model information",
            "/health": "GET - Health check"
        }
    })

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "model_loaded": model is not None,
        "scaler_loaded": scaler is not None,
        "model_accuracy": round(model_accuracy * 100, 2) if model_accuracy else None
    })

@app.route('/predict', methods=['POST'])
def predict_bmi():
    """Predict BMI class based on age, height, and weight"""
    try:
        if model is None or scaler is None:
            return jsonify({"error": "Model not loaded. Please restart the server."}), 503
        
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        required_fields = ['age', 'height', 'weight']
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing field: {field}"}), 400
        
        age = float(data['age'])
        height = float(data['height'])
        weight = float(data['weight'])
        
        if not (0 < age <= 120):
            return jsonify({"error": "Age must be between 1 and 120"}), 400
        if not (0.5 <= height <= 2.5):
            return jsonify({"error": "Height must be between 0.5 and 2.5 meters"}), 400
        if not (10 <= weight <= 500):
            return jsonify({"error": "Weight must be between 10 and 500 kg"}), 400
        
        actual_bmi = weight / (height ** 2)
        actual_class = get_bmi_class(actual_bmi)
        
        input_data = np.array([[age, height, weight]])
        input_scaled = scaler.transform(input_data)
        
        predicted_class = model.predict(input_scaled)[0]
        confidence_scores = model.predict_proba(input_scaled)[0]
        class_names = model.classes_
        
        confidence_dict = {}
        for i, class_name in enumerate(class_names):
            confidence_dict[class_name] = float(confidence_scores[i])
        
        top_predictions = sorted(confidence_dict.items(), key=lambda x: x[1], reverse=True)[:3]
        
        return jsonify({
            "success": True,
            "input": {"age": age, "height": height, "weight": weight},
            "calculated_bmi": round(actual_bmi, 2),
            "actual_class": actual_class,
            "predicted_class": predicted_class,
            "confidence": round(confidence_dict[predicted_class] * 100, 2),
            "all_probabilities": {k: round(v * 100, 2) for k, v in confidence_dict.items()},
            "top_predictions": [(class_name, round(prob * 100, 2)) for class_name, prob in top_predictions],
            "model_accuracy": round(model_accuracy * 100, 2) if model_accuracy else None
        })
        
    except ValueError as e:
        return jsonify({"error": f"Invalid input values: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500

@app.route('/model-info')
def model_info():
    """Get model information"""
    if model is None:
        return jsonify({"error": "Model not loaded"}), 503
        
    return jsonify({
        "model_type": "Random Forest Classifier",
        "features": ["Age", "Height", "Weight"],
        "classes": model.classes_.tolist() if model else [],
        "accuracy": round(model_accuracy * 100, 2) if model_accuracy else None,
        "training_info": {
            "algorithm": "Random Forest",
            "n_estimators": 100,
            "test_size": "20%",
            "random_state": 42
        }
    })

# --- NEW: Chatbot Endpoint ---
@app.route('/chatbot', methods=['POST'])
def chatbot():
    """Chatbot endpoint using HuggingFace API"""
    try:
        data = request.get_json()
        
        if not data or 'message' not in data:
            return jsonify({'error': 'No message provided'}), 400
        
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({'error': 'Empty message'}), 400
        
        # Get response from HuggingFace
        reply = ask_huggingface({"inputs": user_message})
        
        return jsonify({
            'success': True,
            'reply': reply,
            'user_message': user_message
        })
        
    except Exception as e:
        return jsonify({'error': f'Chatbot error: {str(e)}'}), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# Initialize model on startup
if __name__ == '__main__':
    print("=" * 50)
    print("Initializing BMI Prediction API...")
    print("=" * 50)
    
    if load_model():
        print("\n✓ Model loaded successfully!")
        print(f"✓ Model Accuracy: {model_accuracy * 100:.2f}%" if model_accuracy else "")
        print("\nStarting Flask server...")
        print("API available at: http://localhost:5000")
        print("=" * 50)
        app.run(debug=True, host='0.0.0.0', port=5000)
    else:
        print("\n✗ Failed to load/train model.")
        print("Please ensure bmi.csv is available in the same directory.")
        print("=" * 50)
