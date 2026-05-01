import numpy as np
from typing import Dict, Any, Optional, List
from collections import deque

from app.models.schemas import BiofeedbackData

class BiofeedbackDataProcessor:
    def __init__(self):
        self.window_size = 50
        
        self.hr_buffer = deque(maxlen=100)
        self.hrv_buffer = deque(maxlen=50)
        self.gsr_buffer = deque(maxlen=100)
        
        self.eeg_buffers = {
            'alpha': deque(maxlen=30),
            'beta': deque(maxlen=30),
            'theta': deque(maxlen=30),
            'delta': deque(maxlen=30),
            'gamma': deque(maxlen=30)
        }
        
        self.baseline = {
            'hr_mean': 72.0,
            'hr_std': 5.0,
            'hrv_mean': 50.0,
            'hrv_std': 20.0,
            'gsr_mean': 5.0,
            'gsr_std': 1.0,
            'skin_temp_mean': 32.0
        }
    
    def process_sample(self, data: BiofeedbackData) -> Dict[str, Any]:
        self.hr_buffer.append(data.heart_rate)
        if data.hrv:
            self.hrv_buffer.append(data.hrv)
        if data.gsr_tonic:
            self.gsr_buffer.append(data.gsr_tonic)
        
        if data.eeg_alpha:
            self.eeg_buffers['alpha'].append(np.mean(data.eeg_alpha))
        if data.eeg_beta:
            self.eeg_buffers['beta'].append(np.mean(data.eeg_beta))
        if data.eeg_theta:
            self.eeg_buffers['theta'].append(np.mean(data.eeg_theta))
        if data.eeg_delta:
            self.eeg_buffers['delta'].append(np.mean(data.eeg_delta))
        if data.eeg_gamma:
            self.eeg_buffers['gamma'].append(np.mean(data.eeg_gamma))
        
        features = self._extract_features(data)
        
        normalized_features = self._normalize_features(features)
        
        return {
            'raw_features': features,
            'normalized_features': normalized_features,
            'timestamp': data.timestamp.isoformat()
        }
    
    def _extract_features(self, data: BiofeedbackData) -> Dict[str, float]:
        features = {}
        
        if len(self.hr_buffer) >= 10:
            hr_array = np.array(self.hr_buffer)
            features['hr_mean'] = float(np.mean(hr_array))
            features['hr_std'] = float(np.std(hr_array))
            features['hr_trend'] = float(self._calculate_trend(hr_array))
            features['hr_cv'] = float(np.std(hr_array) / np.mean(hr_array)) if np.mean(hr_array) > 0 else 0.0
        
        features['hr'] = data.heart_rate
        
        if data.hrv:
            features['hrv'] = data.hrv
        if data.hrv_sdnn:
            features['hrv_sdnn'] = data.hrv_sdnn
        if data.hrv_rmssd:
            features['hrv_rmssd'] = data.hrv_rmssd
        
        if len(self.hrv_buffer) >= 10:
            hrv_array = np.array(self.hrv_buffer)
            features['hrv_mean'] = float(np.mean(hrv_array))
            features['hrv_trend'] = float(self._calculate_trend(hrv_array))
        
        if data.gsr_tonic:
            features['gsr_tonic'] = data.gsr_tonic
        if data.gsr_phasic:
            features['gsr_phasic'] = data.gsr_phasic
        
        if len(self.gsr_buffer) >= 10:
            gsr_array = np.array(self.gsr_buffer)
            features['gsr_mean'] = float(np.mean(gsr_array))
            features['gsr_std'] = float(np.std(gsr_array))
            features['gsr_trend'] = float(self._calculate_trend(gsr_array))
        
        eeg_features = self._extract_eeg_features(data)
        features.update(eeg_features)
        
        if data.skin_temperature:
            features['skin_temp'] = data.skin_temperature
        if data.respiration_rate:
            features['respiration_rate'] = data.respiration_rate
        
        return features
    
    def _extract_eeg_features(self, data: BiofeedbackData) -> Dict[str, float]:
        features = {}
        
        bands = {
            'alpha': data.eeg_alpha,
            'beta': data.eeg_beta,
            'theta': data.eeg_theta,
            'delta': data.eeg_delta,
            'gamma': data.eeg_gamma
        }
        
        for band_name, band_data in bands.items():
            if band_data:
                mean_power = np.mean(band_data)
                features[f'eeg_{band_name}_mean'] = float(mean_power)
                features[f'eeg_{band_name}_std'] = float(np.std(band_data))
        
        if all(features.get(f'eeg_{b}_mean') for b in ['alpha', 'beta', 'theta', 'delta']):
            alpha = features['eeg_alpha_mean']
            beta = features['eeg_beta_mean']
            theta = features['eeg_theta_mean']
            delta = features['eeg_delta_mean']
            
            total = alpha + beta + theta + delta + 1e-10
            
            features['eeg_alpha_ratio'] = float(alpha / total)
            features['eeg_beta_ratio'] = float(beta / total)
            features['eeg_theta_ratio'] = float(theta / total)
            features['eeg_delta_ratio'] = float(delta / total)
            
            features['eeg_alpha_beta_ratio'] = float(alpha / (beta + 1e-10))
            features['eeg_theta_alpha_ratio'] = float(theta / (alpha + 1e-10))
            
            features['attention_index'] = float(beta / (alpha + theta + 1e-10))
            features['meditation_index'] = float(alpha / (beta + theta + 1e-10))
        
        for band_name, buffer in self.eeg_buffers.items():
            if len(buffer) >= 10:
                buffer_array = np.array(buffer)
                features[f'eeg_{band_name}_trend'] = float(self._calculate_trend(buffer_array))
        
        return features
    
    def _calculate_trend(self, values: np.ndarray) -> float:
        if len(values) < 2:
            return 0.0
        
        x = np.arange(len(values))
        y = values
        
        slope, _ = np.polyfit(x, y, 1)
        
        normalized_slope = slope / (np.mean(np.abs(y)) + 1e-10)
        
        return normalized_slope
    
    def _normalize_features(self, features: Dict[str, float]) -> Dict[str, float]:
        normalized = {}
        
        if 'hr' in features:
            hr = features['hr']
            normalized['hr_normalized'] = float(
                np.clip((hr - self.baseline['hr_mean']) / (self.baseline['hr_std'] * 2), -1, 1)
            )
        
        if 'hrv' in features:
            hrv = features['hrv']
            normalized['hrv_normalized'] = float(
                np.clip((hrv - self.baseline['hrv_mean']) / (self.baseline['hrv_std'] * 2), -1, 1)
            )
        
        if 'gsr_tonic' in features:
            gsr = features['gsr_tonic']
            normalized['gsr_normalized'] = float(
                np.clip((gsr - self.baseline['gsr_mean']) / (self.baseline['gsr_std'] * 2), -1, 1)
            )
        
        if 'eeg_alpha_ratio' in features:
            normalized['alpha_ratio'] = features['eeg_alpha_ratio']
        if 'eeg_beta_ratio' in features:
            normalized['beta_ratio'] = features['eeg_beta_ratio']
        if 'eeg_alpha_beta_ratio' in features:
            normalized['alpha_beta_ratio'] = float(
                np.clip(features['eeg_alpha_beta_ratio'] / 3.0, 0, 1)
            )
        
        if 'attention_index' in features:
            normalized['attention_score'] = float(
                np.clip(features['attention_index'] / 2.0, 0, 1)
            )
        if 'meditation_index' in features:
            normalized['meditation_score'] = float(
                np.clip(features['meditation_index'] / 2.0, 0, 1)
            )
        
        if 'hr_trend' in features:
            normalized['hr_trend'] = float(np.clip(features['hr_trend'] * 10, -1, 1))
        if 'hrv_trend' in features:
            normalized['hrv_trend'] = float(np.clip(features['hrv_trend'] * 10, -1, 1))
        
        return normalized
    
    def update_baseline(self, data_list: List[BiofeedbackData]):
        if len(data_list) < 10:
            return
        
        hrs = [d.heart_rate for d in data_list]
        hrvs = [d.hrv for d in data_list if d.hrv]
        gsrs = [d.gsr_tonic for d in data_list if d.gsr_tonic]
        temps = [d.skin_temperature for d in data_list if d.skin_temperature]
        
        if hrs:
            self.baseline['hr_mean'] = float(np.mean(hrs))
            self.baseline['hr_std'] = float(np.std(hrs))
        if hrvs:
            self.baseline['hrv_mean'] = float(np.mean(hrvs))
            self.baseline['hrv_std'] = float(np.std(hrvs))
        if gsrs:
            self.baseline['gsr_mean'] = float(np.mean(gsrs))
            self.baseline['gsr_std'] = float(np.std(gsrs))
        if temps:
            self.baseline['skin_temp_mean'] = float(np.mean(temps))

processor = BiofeedbackDataProcessor()
