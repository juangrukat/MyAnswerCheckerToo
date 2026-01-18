
import os
import tempfile
from PyQt6.QtMultimedia import QMediaRecorder, QMediaCaptureSession, QAudioInput, QMediaFormat
from PyQt6.QtCore import QUrl, QObject, pyqtSignal, QStandardPaths
import logging

logger = logging.getLogger(__name__)

class AudioManager(QObject):
    """Manages audio recording using QtMultimedia"""
    
    recording_finished = pyqtSignal(str)  # Emits filepath when recording stops
    error_occurred = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.session = QMediaCaptureSession()
        self.audio_input = QAudioInput()
        self.recorder = QMediaRecorder()
        
        self.session.setAudioInput(self.audio_input)
        self.session.setRecorder(self.recorder)
        
        self.recorder.errorOccurred.connect(self._handle_error)
        self.recorder.recorderStateChanged.connect(self._on_state_changed)
        
        self.output_path = ""
        self._expecting_stop = False
        
        # Configure for M4A/AAC which is widely supported
        self.media_format = QMediaFormat()
        self.media_format.setFileFormat(QMediaFormat.FileFormat.MPEG4)
        self.media_format.setAudioCodec(QMediaFormat.AudioCodec.AAC)
        self.recorder.setMediaFormat(self.media_format)

    def start_recording(self):
        """Starts recording audio to a temporary file"""
        try:
            # Create temp file path
            temp_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation)
            self.output_path = os.path.join(temp_dir, "anki_mic_input.m4a")
            
            # Remove existing file if needed
            if os.path.exists(self.output_path):
                os.remove(self.output_path)
                
            self.recorder.setOutputLocation(QUrl.fromLocalFile(self.output_path))
            self.recorder.record()
            self._expecting_stop = False
            logger.info("Recording started")
            
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.error_occurred.emit(str(e))

    def stop_recording(self):
        """Request to stop recording"""
        try:
            if self.recorder.recorderState() == QMediaRecorder.RecorderState.RecordingState:
                self._expecting_stop = True
                self.recorder.stop()
                logger.info("Stop recording requested")
        except Exception as e:
            logger.error(f"Failed to stop recording: {e}")
            self.error_occurred.emit(str(e))

    def _on_state_changed(self, state):
        """Handle recorder state changes"""
        if state == QMediaRecorder.RecorderState.StoppedState:
            logger.info("Recorder stopped")
            if self._expecting_stop:
                self._expecting_stop = False
                # Verify file exists
                if os.path.exists(self.output_path) and os.path.getsize(self.output_path) > 0:
                     self.recording_finished.emit(self.output_path)
                else:
                     logger.warning("Recording finished but file is empty or missing")
                     # Emit error or just ignore? Better to warn user.
                     # self.error_occurred.emit("Recording failed (empty file)")

    def _handle_error(self):
        err_msg = self.recorder.errorString()
        logger.error(f"Recorder error: {err_msg}")
        self.error_occurred.emit(err_msg)
