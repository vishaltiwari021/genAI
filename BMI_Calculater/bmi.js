 const API_BASE_URL = 'http://localhost:5000';
        
        // Status indicator
        const statusIndicator = document.getElementById('status-indicator');
        
        // Check API status
        async function checkAPIStatus() {
            try {
                const response = await fetch(`${API_BASE_URL}/health`);
                if (response.ok) {
                    statusIndicator.textContent = 'API Online';
                    statusIndicator.className = 'status-indicator status-online';
                    return true;
                }
            } catch (error) {
                statusIndicator.textContent = 'API Offline';
                statusIndicator.className = 'status-indicator status-offline';
                return false;
            }
            return false;
        }

        // Load model information
        async function loadModelInfo() {
            try {
                const response = await fetch(`${API_BASE_URL}/model-info`);
                if (!response.ok) throw new Error('Failed to load model info');
                
                const data = await response.json();
                
                const infoItems = document.querySelectorAll('.info-item');
                infoItems[0].querySelector('p').textContent = data.model_type || 'Random Forest';
                infoItems[1].querySelector('p').textContent = `${data.accuracy}%` || 'N/A';
                infoItems[2].querySelector('p').textContent = data.features?.join(', ') || 'Age, Height, Weight';
                infoItems[3].querySelector('p').textContent = `${data.classes?.length || 6} Categories`;
                
            } catch (error) {
                console.error('Error loading model info:', error);
            }
        }

        // Get BMI class styling
        function getBMIClassStyle(className) {
            const classMap = {
                'Underweight': 'underweight',
                'Normal Weight': 'normal-weight',
                'Overweight': 'overweight',
                'Obese Class 1': 'obese-class-1',
                'Obese Class 2': 'obese-class-2',
                'Obese Class 3': 'obese-class-3'
            };
            return classMap[className] || '';
        }

        // Format results
        function displayResults(data) {
            const resultsContent = document.getElementById('results-content');
            
            resultsContent.innerHTML = `
                <div class="bmi-display">
                    <div class="bmi-value">${data.calculated_bmi}</div>
                    <div class="bmi-class ${getBMIClassStyle(data.predicted_class)}">${data.predicted_class}</div>
                    <div class="confidence-score">Confidence: ${data.confidence}%</div>
                </div>
                
                <div class="result-card">
                    <h3 style="margin-bottom: 15px; color: #555;">Input Summary</h3>
                    <p><strong>Age:</strong> ${data.input.age} years</p>
                    <p><strong>Height:</strong> ${data.input.height} m</p>
                    <p><strong>Weight:</strong> ${data.input.weight} kg</p>
                    <p><strong>Calculated BMI:</strong> ${data.calculated_bmi}</p>
                </div>
                
                <div class="predictions-list">
                    <h3 style="margin-bottom: 15px; color: #555;">All Predictions</h3>
                    ${data.top_predictions.map(([className, probability]) => `
                        <div class="prediction-item">
                            <span class="prediction-class">${className}</span>
                            <span class="prediction-probability">${probability}%</span>
                        </div>
                    `).join('')}
                </div>
            `;
        }

        // Handle form submission
        document.getElementById('bmi-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const submitBtn = document.getElementById('predict-btn');
            const resultsContent = document.getElementById('results-content');
            
            // Get form data
            const formData = new FormData(e.target);
            const data = {
                age: parseFloat(formData.get('age')),
                height: parseFloat(formData.get('height')),
                weight: parseFloat(formData.get('weight'))
            };
            
            // Show loading
            submitBtn.disabled = true;
            submitBtn.textContent = 'Predicting...';
            resultsContent.innerHTML = `
                <div class="loading">
                    <div class="spinner"></div>
                    <span>Analyzing patient data...</span>
                </div>
            `;
            
            try {
                const response = await fetch(`${API_BASE_URL}/predict`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(data)
                });
                
                const result = await response.json();
                
                if (!response.ok) {
                    throw new Error(result.error || 'Prediction failed');
                }
                
                displayResults(result);
                
            } catch (error) {
                resultsContent.innerHTML = `
                    <div class="error">
                        <strong>Error:</strong> ${error.message}
                    </div>
                `;
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Predict BMI Classification';
            }
        });

        // Initialize app
        async function initializeApp() {
            const isOnline = await checkAPIStatus();
            if (isOnline) {
                await loadModelInfo();
            }
        }

        // Check API status periodically
        setInterval(checkAPIStatus, 30000);

        // Initialize on page load
        initializeApp();