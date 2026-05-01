import numpy as np
from typing import Optional, Dict, Any
from datetime import datetime
import asyncio
from collections import deque

from app.models.schemas import BiofeedbackData, EmotionState

class WearableDataSimulator:
    def __init__(self):
        self.sampling_rate = 50
        
        self._base_hr = 72.0
        self._hr_variability = 3.0
        self._current_hr = self._base_hr
        
        self._base_gsr = 5.0
        self._gsr_variability = 0.5
        self._current_gsr = self._base_gsr
        
        self._base_temp = 32.0
        self._temp_variability = 0.2
        self._current_temp = self._base_temp
        
        self._eeg_channels = 8
        self._eeg_frequency_bands = {
            'delta': (0.5, 4),
            'theta': (4, 8),
            'alpha': (8, 13),
            'beta': (13, 30),
            'gamma': (30, 50)
        }
        
        self._current_emotion_state = EmotionState.NEUTRAL
        self._emotion_transition_speed = 0.05
        
        self._hr_history = deque(maxlen=100)
        self._gsr_history = deque(maxlen=100)
        
        self._time = 0.0
        
        self._is_running = False
        self._simulation_task = None
    
    def set_emotion_state(self, emotion: EmotionState):
        self._current_emotion_state = emotion
    
    def get_current_emotion(self) -> EmotionState:
        return self._current_emotion_state
    
    def _get_emotion_effects(self) -> Dict[str, float]:
        effects = {
            'hr_offset': 0.0,
            'hrv_modulation': 1.0,
            'gsr_offset': 0.0,
            'eeg_alpha_mod': 1.0,
            'eeg_beta_mod': 1.0,
            'eeg_theta_mod': 1.0,
            'respiration_rate': 15.0
        }
        
        if self._current_emotion_state == EmotionState.VERY_STRESSED:
            effects['hr_offset'] = 25.0
            effects['hrv_modulation'] = 0.5
            effects['gsr_offset'] = 2.0
            effects['eeg_alpha_mod'] = 0.4
            effects['eeg_beta_mod'] = 2.0
            effects['respiration_rate'] = 22.0
        elif self._current_emotion_state == EmotionState.STRESSED:
            effects['hr_offset'] = 15.0
            effects['hrv_modulation'] = 0.7
            effects['gsr_offset'] = 1.0
            effects['eeg_alpha_mod'] = 0.6
            effects['eeg_beta_mod'] = 1.5
            effects['respiration_rate'] = 19.0
        elif self._current_emotion_state == EmotionState.ANXIOUS:
            effects['hr_offset'] = 18.0
            effects['hrv_modulation'] = 0.6
            effects['gsr_offset'] = 1.5
            effects['eeg_alpha_mod'] = 0.5
            effects['eeg_beta_mod'] = 1.8
            effects['eeg_theta_mod'] = 1.2
            effects['respiration_rate'] = 20.0
        elif self._current_emotion_state == EmotionState.EXCITED:
            effects['hr_offset'] = 12.0
            effects['hrv_modulation'] = 1.2
            effects['gsr_offset'] = 0.5
            effects['eeg_alpha_mod'] = 0.8
            effects['eeg_beta_mod'] = 1.3
            effects['eeg_gamma_mod'] = 1.5
            effects['respiration_rate'] = 18.0
        elif self._current_emotion_state == EmotionState.RELAXED:
            effects['hr_offset'] = -8.0
            effects['hrv_modulation'] = 1.5
            effects['gsr_offset'] = -0.8
            effects['eeg_alpha_mod'] = 1.5
            effects['eeg_beta_mod'] = 0.6
            effects['eeg_theta_mod'] = 1.2
            effects['respiration_rate'] = 12.0
        elif self._current_emotion_state == EmotionState.VERY_RELAXED:
            effects['hr_offset'] = -15.0
            effects['hrv_modulation'] = 2.0
            effects['gsr_offset'] = -1.5
            effects['eeg_alpha_mod'] = 2.0
            effects['eeg_beta_mod'] = 0.4
            effects['eeg_theta_mod'] = 1.5
            effects['eeg_delta_mod'] = 1.3
            effects['respiration_rate'] = 10.0
        elif self._current_emotion_state == EmotionState.CALM:
            effects['hr_offset'] = -5.0
            effects['hrv_modulation'] = 1.3
            effects['gsr_offset'] = -0.5
            effects['eeg_alpha_mod'] = 1.3
            effects['eeg_beta_mod'] = 0.7
            effects['respiration_rate'] = 13.0
        
        return effects
    
    def _generate_heart_rate(self, effects: Dict[str, float]) -> float:
        target_hr = self._base_hr + effects['hr_offset']
        
        self._current_hr += (target_hr - self._current_hr) * 0.1
        
        noise = np.random.normal(0, self._hr_variability * effects['hrv_modulation'])
        respiratory_mod = np.sin(self._time * 0.3) * 2.0
        
        hr = self._current_hr + noise + respiratory_mod
        hr = max(40, min(180, hr))
        
        self._hr_history.append(hr)
        return hr
    
    def _calculate_hrv_metrics(self) -> Dict[str, float]:
        if len(self._hr_history) < 20:
            return {'hrv': 50.0, 'sdnn': 40.0, 'rmssd': 35.0}
        
        rr_intervals = 60000.0 / np.array(self._hr_history)
        
        sdnn = np.std(rr_intervals)
        diff_rr = np.diff(rr_intervals)
        rmssd = np.sqrt(np.mean(diff_rr ** 2))
        
        hrv = rmssd * 1.5
        
        return {
            'hrv': float(hrv),
            'sdnn': float(sdnn),
            'rmssd': float(rmssd)
        }
    
    def _generate_gsr(self, effects: Dict[str, float]) -> Dict[str, float]:
        target_gsr = self._base_gsr + effects['gsr_offset']
        
        self._current_gsr += (target_gsr - self._current_gsr) * 0.05
        
        noise = np.random.normal(0, self._gsr_variability)
        
        spike_prob = 0.02
        spike = 0.0
        if np.random.random() < spike_prob:
            spike = np.random.uniform(0.5, 2.0)
        
        tonic = max(1.0, self._current_gsr + noise * 0.1)
        phasic = noise + spike
        
        self._gsr_history.append(tonic)
        return {
            'tonic': float(tonic),
            'phasic': float(phasic)
        }
    
    def _generate_eeg(self, effects: Dict[str, float]) -> Dict[str, list]:
        bands = {}
        
        for band_name in ['alpha', 'beta', 'theta', 'delta', 'gamma']:
            mod_key = f'eeg_{band_name}_mod'
            modulation = effects.get(mod_key, 1.0)
            
            base_power = {
                'delta': 30.0,
                'theta': 15.0,
                'alpha': 20.0,
                'beta': 10.0,
                'gamma': 5.0
            }[band_name]
            
            channel_powers = []
            for _ in range(self._eeg_channels):
                noise = np.random.normal(0, base_power * 0.2)
                temporal_mod = np.sin(self._time * np.random.uniform(0.1, 0.5)) * 0.1 + 1.0
                power = base_power * modulation * temporal_mod + noise
                power = max(0, power)
                channel_powers.append(float(power))
            
            bands[band_name] = channel_powers
        
        return {
            'eeg_alpha': bands['alpha'],
            'eeg_beta': bands['beta'],
            'eeg_theta': bands['theta'],
            'eeg_delta': bands['delta'],
            'eeg_gamma': bands['gamma']
        }
    
    def _generate_skin_temp(self) -> float:
        target_temp = self._base_temp + np.sin(self._time * 0.01) * 0.5
        self._current_temp += (target_temp - self._current_temp) * 0.01
        noise = np.random.normal(0, self._temp_variability * 0.1)
        return float(self._current_temp + noise)
    
    def generate_sample(self) -> BiofeedbackData:
        self._time += 1.0 / self.sampling_rate
        
        effects = self._get_emotion_effects()
        
        heart_rate = self._generate_heart_rate(effects)
        hrv_metrics = self._calculate_hrv_metrics()
        gsr_data = self._generate_gsr(effects)
        eeg_data = self._generate_eeg(effects)
        skin_temp = self._generate_skin_temp()
        
        return BiofeedbackData(
            timestamp=datetime.now(),
            heart_rate=heart_rate,
            hrv=hrv_metrics['hrv'],
            hrv_sdnn=hrv_metrics['sdnn'],
            hrv_rmssd=hrv_metrics['rmssd'],
            eeg_alpha=eeg_data['eeg_alpha'],
            eeg_beta=eeg_data['eeg_beta'],
            eeg_theta=eeg_data['eeg_theta'],
            eeg_delta=eeg_data['eeg_delta'],
            eeg_gamma=eeg_data['eeg_gamma'],
            gsr_tonic=gsr_data['tonic'],
            gsr_phasic=gsr_data['phasic'],
            skin_temperature=skin_temp,
            respiration_rate=effects['respiration_rate']
        )
    
    async def start_simulation(self):
        self._is_running = True
        self._time = 0.0
        
    async def stop_simulation(self):
        self._is_running = False
    
    def is_active(self) -> bool:
        return self._is_running

simulator = WearableDataSimulator()
