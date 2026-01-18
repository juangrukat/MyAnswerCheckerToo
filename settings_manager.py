from typing import Dict, Any, List, Optional, Protocol, TypeVar, Union, cast
from dataclasses import dataclass
from aqt.qt import QSettings

import logging
from aqt import mw

logger = logging.getLogger(__name__)

class SettingsObserver(Protocol):
    """Protocol for observers receiving settings change notifications"""
    def update_config(self, settings: Dict[str, Any]) -> None:
        """Called when settings are changed"""
        ...

@dataclass
class Settings:
    """Class to hold settings data"""
    providerType: str = "openai"
    modelName: str = "gpt-4o-mini"
    openaiTranscriptionModel: str = "gpt-4o-mini-transcribe"
    openaiApiKey: str = ""
    openaiBaseUrl: str = ""
# ... (lines 19-30 omitted for brevity in thought, but assuming context match)
    debug_logging: bool = False

class SettingsError(Exception):
    """Exception class for settings-related errors"""
    pass

class SettingsManager:
    """Class for managing settings"""
    
    ORGANIZATION: str = "LLM_response_evaluator"
    APPLICATION: str = "Settings"
    
    def __init__(self) -> None:
        self._settings: QSettings = QSettings(self.ORGANIZATION, self.APPLICATION)
        self._observers: List[SettingsObserver] = []
        self._current_settings: Settings = Settings()
        self._load_initial_settings()
    
    def _load_initial_settings(self) -> None:
        """Load initial settings"""
        try:
            settings_dict = self.load_settings()
            for key, value in settings_dict.items():
                if hasattr(self._current_settings, key):
                    setattr(self._current_settings, key, value)
        except Exception as e:
            logger.error(f"Failed to load initial settings: {str(e)}")
            # Keep default values

    def add_observer(self, observer: SettingsObserver) -> None:
        """Add an observer to receive settings change notifications"""
        if observer not in self._observers:
            self._observers.append(observer)
            logger.debug(f"Observer added: {observer.__class__.__name__}")
    
    def remove_observer(self, observer: SettingsObserver) -> None:
        """Remove observer"""
        if observer in self._observers:
            self._observers.remove(observer)
            logger.debug(f"Observer removed: {observer.__class__.__name__}")
    
    def notify_observers(self, settings: Dict[str, Any]) -> None:
        """Notify all observers of settings changes"""
        for observer in self._observers:
            try:
                observer.update_config(settings)
            except Exception as e:
                logger.error(f"Observer notification failed: {observer.__class__.__name__} - {str(e)}")
    
    def load_settings(self) -> Dict[str, Any]:
        """Load settings"""
        try:
            settings = {}
            current = self._current_settings.__dict__
            
            for key, default_value in current.items():
                value = self._settings.value(key, default_value)
                
                # Type conversion (preventing bool being cast from string 'false' to True)
                if isinstance(default_value, bool):
                    if isinstance(value, bool):
                        pass
                    elif isinstance(value, (int, float)):
                        value = bool(value)
                    elif isinstance(value, str):
                        value_lower = value.strip().lower()
                        value = value_lower in ("1", "true", "yes", "on")
                    else:
                        value = bool(value)
                elif isinstance(default_value, int):
                    value = int(value)
                elif isinstance(default_value, float):
                    value = float(value)
                
                settings[key] = value
            
            return settings
            
        except Exception as e:
            logger.error(f"Failed to load settings: {str(e)}")
            return self._current_settings.__dict__.copy()
    
    def save_settings(self, settings: Dict[str, Any]) -> bool:
        """Save settings"""
        try:
            # Validate settings
            self._validate_settings(settings)
            
            # Save settings
            for key, value in settings.items():
                self._settings.setValue(key, value)
                if hasattr(self._current_settings, key):
                    setattr(self._current_settings, key, value)
            
            # Update global settings
            mw.llm_addon_settings = settings.copy()
            
            # Set logging level
            debug_logging = settings.get("debug_logging", False)
            logger.setLevel(logging.DEBUG if debug_logging else logging.INFO)
            
            # Notify observers
            self.notify_observers(settings)
            
            logger.debug("Settings saved successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save settings: {str(e)}")
            return False
    
    def _validate_settings(self, settings: Dict[str, Any]) -> None:
        """Validate settings values"""
        try:
            # Check required fields
            required_fields = ["providerType", "modelName", "temperature"]
            for field in required_fields:
                if field not in settings:
                    raise SettingsError(f"Missing required setting: {field}")
            
            # Check value ranges
            if "temperature" in settings:
                temp = float(settings["temperature"])
                if not 0.0 <= temp <= 1.0:
                    raise SettingsError("temperature must be between 0.0 and 1.0")
            
            # Check thresholds
            thresholds = ["easyThreshold", "goodThreshold", "hardThreshold"]
            for threshold in thresholds:
                if threshold in settings:
                    value = int(settings[threshold])
                    if not 0 <= value <= 100:
                        raise SettingsError(f"{threshold} must be between 0 and 100")
            
        except ValueError as e:
            raise SettingsError(f"Invalid settings value format: {str(e)}")
    
    def get_value(self, key: str, default: Any = None) -> Any:
        """Retrieve specific setting value"""
        try:
            if hasattr(self._current_settings, key):
                return getattr(self._current_settings, key)
            return self._settings.value(key, default)
        except Exception as e:
            logger.error(f"Failed to retrieve setting value ({key}): {str(e)}")
            return default
    
    def set_value(self, key: str, value: Any) -> bool:
        """Change specific setting value"""
        try:
            # 설정값 검증
            test_settings = self.load_settings()
            test_settings[key] = value
            self._validate_settings(test_settings)
            
            # Save setting
            self._settings.setValue(key, value)
            if hasattr(self._current_settings, key):
                setattr(self._current_settings, key, value)
            
            # Load all settings
            current_settings = self.load_settings()
            
            # Notify observers
            self.notify_observers(current_settings)
            
            logger.debug(f"Setting updated: {key} = {value}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update setting value ({key}): {str(e)}")
            return False

# Global settings manager instance
settings_manager = SettingsManager() 