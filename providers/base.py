import logging
import os
import time
import traceback
import base64
from abc import ABC, abstractmethod
from datetime import datetime
import requests
import random
import re
from typing import Optional, Any, Dict, List, Generator, Callable, TypeVar, Union, cast, Protocol
import concurrent.futures
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

# Logging setup
# providers/base.py is one level deep, so we go up one level for logs
addon_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
log_file_path = os.path.join(addon_dir, 'MyAnswerChecker_debug.log')
os.makedirs(addon_dir, exist_ok=True)

# Create a logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Create a file handler
file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)

# Create formatters
debug_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s\n'
    'File: %(filename)s:%(lineno)d\n'
    'Function: %(funcName)s\n'
    'Message: %(message)s\n'
)

error_formatter = logging.Formatter(
    '\n=== Error Log ===\n'
    '%(asctime)s - %(name)s - %(levelname)s\n'
    'File: %(filename)s:%(lineno)d\n'
    'Function: %(funcName)s\n'
    'Message: %(message)s\n'
    'Stack Trace:\n%(stack_trace)s\n'
    '================\n'
)

class ErrorLogFilter(logging.Filter):
    """Filter that adds stack traces to error logs"""
    def filter(self, record):
        if record.levelno >= logging.ERROR:
            record.stack_trace = traceback.format_stack()
        return True

# Add formatter and filter to handler
file_handler.setFormatter(debug_formatter)
file_handler.addFilter(ErrorLogFilter())

# Add the handler to the logger
logger.addHandler(file_handler)

def log_error(e, context=None):
    """Utility function for detailed error logging"""
    error_info = {
        'timestamp': datetime.now().isoformat(),
        'error_type': type(e).__name__,
        'error_message': str(e),
        'stack_trace': traceback.format_exc(),
        'context': context or {}
    }
    
    logger.error(
        "\n=== Error Details ===\n"
        f"Time: {error_info['timestamp']}\n"
        f"Type: {error_info['error_type']}\n"
        f"Message: {error_info['error_message']}\n"
        f"Context: {error_info['context']}\n"
        f"Stack Trace:\n{error_info['stack_trace']}\n"
        "===================="
    )
    return error_info

class LLMProviderError(Exception):
    """LLM provider base exception class"""
    def __init__(self, message, help_text=None):
        super().__init__(message)
        self.help_text = help_text or "Please try again later."

class APIConnectionError(LLMProviderError):
    """API connection exception"""
    def __init__(self, message):
        help_texts = {
            "timeout": "Please check your internet connection and try again.",
            "rate_limit": "You're being rate-limited. Please try again later.",
            "connection": "Please verify your internet connection."
        }
        
        if "timed out" in message or "시간이 초과" in message:
            help_text = help_texts["timeout"]
        elif "limit exceeded" in message or "한도를 초과" in message:
            help_text = help_texts["rate_limit"]
        else:
            help_text = help_texts["connection"]
            
        super().__init__(f"Failed to connect to the AI server: {message}", help_text)

class APIResponseError(LLMProviderError):
    """API response processing exception"""
    def __init__(self, message):
        help_texts = {
            "empty": "Please try again. If the issue persists, consider selecting a different AI model in Settings.",
            "format": "Please try again later. If the issue continues, consider selecting a different AI model in Settings."
        }
        
        if "empty response" in message or "빈 응답" in message:
            help_text = help_texts["empty"]
        else:
            help_text = help_texts["format"]
            
        super().__init__(f"Unable to process the AI response: {message}", help_text)

class InvalidAPIKeyError(LLMProviderError):
    """Invalid API key exception"""
    def __init__(self, message):
        help_text = "Please check your API key in Settings and ensure it is entered correctly."
        super().__init__("Invalid API key", help_text)

class RetryWithExponentialBackoff:
    """Exponential backoff retry decorator"""
    def __init__(self, max_retries=3, base_delay=1, max_delay=8):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

    def __call__(self, func):
        def wrapper(*args, **kwargs):
            retry_count = 0
            last_error = None
            
            while retry_count < self.max_retries:
                try:
                    logger.debug(
                        f"API request attempt {retry_count + 1}/{self.max_retries}\n"
                        f"Function: {func.__name__}\n"
                        f"Args: {args}\n"
                        f"Kwargs: {kwargs}"
                    )
                    return func(*args, **kwargs)
                    
                except requests.exceptions.RequestException as e:
                    retry_count += 1
                    last_error = e
                    
                    error_context = {
                        'attempt': retry_count,
                        'max_retries': self.max_retries,
                        'function': func.__name__,
                        'args': args,
                        'kwargs': kwargs
                    }
                    
                    if retry_count == self.max_retries:
                        log_error(e, error_context)
                        raise APIConnectionError(f"API connection failed: {str(e)}")
                    
                    delay = min(self.base_delay * (2 ** (retry_count - 1)), self.max_delay)
                    logger.warning(
                        f"API call failed (attempt {retry_count}/{self.max_retries})\n"
                        f"Error: {str(e)}\n"
                        f"Delay: retrying in {delay} seconds"
                    )
                    time.sleep(delay)
                    
            return None
        return wrapper

class APIResponse(Protocol):
    """Protocol for API response"""
    status_code: int
    text: str
    def json(self) -> Dict[str, Any]: ...

class LLMProvider(ABC):
    """LLM service call base class"""
    def __init__(self):
        self.retry_config = {
            'max_retries': 3,
            'base_delay': 1,
            'max_delay': 8
        }
        self.thread_pool: ThreadPoolExecutor = ThreadPoolExecutor(max_workers=3)

    @abstractmethod
    def call_api(self, system_message: str, user_message: str, images: Optional[List[Dict[str, str]]] = None, temperature: float = 0.2) -> str:
        """Call the LLM API and retrieve a response"""
        pass

    def _retry_with_exponential_backoff(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Exponential backoff retry logic"""
        retry_count = 0
        last_error = None
        
        while retry_count < self.retry_config['max_retries']:
            try:
                logger.debug(
                    f"API request attempt {retry_count + 1}/{self.retry_config['max_retries']}\n"
                    f"Function: {func.__name__}\n"
                    f"Args: {args}\n"
                    f"Kwargs: {kwargs}"
                )
                return func(*args, **kwargs)
                
            except requests.exceptions.RequestException as e:
                retry_count += 1
                last_error = e
                
                error_context = {
                    'attempt': retry_count,
                    'max_retries': self.retry_config['max_retries'],
                    'function': func.__name__,
                    'args': args,
                    'kwargs': kwargs
                }
                
                if retry_count == self.retry_config['max_retries']:
                    log_error(e, error_context)
                    raise APIConnectionError(f"API connection failed: {str(e)}")
                
                delay = min(self.retry_config['base_delay'] * (2 ** (retry_count - 1)), self.retry_config['max_delay'])
                logger.warning(
                    f"API call failed (attempt {retry_count}/{self.retry_config['max_retries']})\n"
                    f"Error: {str(e)}\n"
                    f"Delay: retrying in {delay} seconds"
                )
                time.sleep(delay)
        
        if last_error:
            raise APIConnectionError(f"Maximum retries exceeded: {str(last_error)}")
        return None

    def _make_api_request(self, headers: Dict[str, str], data: Dict[str, Any], url: Optional[str] = None) -> Any:
        """Send an API request and retrieve a response"""
        try:
            if url is None:
                # This should be overridden by subclasses or provided
                raise ValueError("URL must be provided")
            
            # Mask URL for logging
            masked_url = re.sub(r'(key=)([^&]+)', r'\1****', url) if 'key=' in url else url
            
            logger.info(
                "API request started:\n"
                f"URL: {masked_url}\n"
                f"Headers: {headers}\n"
                f"Data keys: {list(data.keys()) if isinstance(data, dict) else 'NotDict'}"
            )
            
            t0 = time.time()
            response = requests.post(url, headers=headers, json=data, timeout=60)
            network_time = time.time() - t0
            logger.info(f"[TRACE] Network Request to {masked_url}: {network_time:.4f}s")
            
            logger.debug(
                "API response received:\n"
                f"Status Code: {response.status_code}\n"
                f"Response Headers: {dict(response.headers)}"
            )
            
            if response.status_code == 401:
                logger.error(f"Authentication failed - API key issue: {response.text}")
                raise InvalidAPIKeyError("Invalid API key.")
            elif response.status_code == 429:
                logger.warning(f"Rate limit exceeded: {response.text}")
                raise APIConnectionError("API rate limit exceeded.")
            elif response.status_code == 500:
                logger.error(f"Server internal error: {response.text}")
                raise APIConnectionError("The AI server is experiencing a temporary issue.")
            elif response.status_code == 503:
                logger.error(f"Service unavailable: {response.text}")
                raise APIConnectionError("The AI server is temporarily unavailable.")
            elif response.status_code != 200:
                logger.error(
                    f"Unexpected status code: {response.status_code}\n"
                    f"Response: {response.text}"
                )
                raise APIConnectionError(f"AI server error (status code: {response.status_code})")
            
            response.raise_for_status()
            response_json = response.json()
            
            logger.debug(f"API response content: {response_json}")
            return response_json
            
        except requests.exceptions.Timeout as e:
            log_error(e, {'url': url, 'timeout': 60})
            raise APIConnectionError("The request timed out.")
        except requests.exceptions.ConnectionError as e:
            log_error(e, {'url': url})
            raise APIConnectionError("Unable to connect to the server.")
        except requests.exceptions.RequestException as e:
            log_error(e, {'url': url, 'response_text': getattr(e.response, 'text', None)})
            raise APIConnectionError("An error occurred during the request.")
        except ValueError as e:
            # Handle JSON decode error
            log_error(e, {'response_text': getattr(locals().get('response'), 'text', None)})
            raise APIResponseError("Unable to process the response.")
        except Exception as e:
            log_error(e, {'url': url, 'response': locals().get('response')})
            raise

    def cleanup(self) -> None:
        """Clean up resources"""
        self.thread_pool.shutdown(wait=True)

class OpenAIProvider(LLMProvider):
    """OpenAI API Provider"""
    
    def __init__(self, api_key: str, base_url: str = "https://api.openai.com", model_name: str = "gpt-4o-mini", temperature: float = 0.7, transcription_model: str = "whisper-1"):
        super().__init__()
        # Validate Base URL
        if not base_url:
            base_url = "https://api.openai.com"
        # Validate Model
        if not model_name:
            model_name = "gpt-4o-mini"
        if not transcription_model:
            transcription_model = "whisper-1"
            
        logger.info(
            f"OpenAI provider initialized:\n"
            f"Model: {model_name}\n"
            f"Base URL: {base_url}\n"
            f"Transcription Model: {transcription_model}"
        )
        
        self.api_key = api_key
        self.base_url = base_url
        self.model_name = model_name
        self.transcription_model = transcription_model
        self.system_prompt = "You are a helpful assistant."

    def transcribe_audio(self, audio_path: str) -> str:
        """Transcribe audio file using OpenAI Whisper API"""
        try:
            url = f"{self.base_url}/v1/audio/transcriptions"
            # Adjust URL if using default OpenAI base URL to ensure integrity, or trust user's base_url
            if "api.openai.com" in self.base_url and not url.startswith("https://api.openai.com"):
                 url = "https://api.openai.com/v1/audio/transcriptions"

            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }
            
            logger.debug(f"Starting audio transcription for: {audio_path} using model {self.transcription_model}")
            
            with open(audio_path, "rb") as audio_file:
                files = {
                    "file": audio_file,
                    "model": (None, self.transcription_model)
                }
                response = requests.post(url, headers=headers, files=files, timeout=60)
                
            if response.status_code != 200:
                logger.error(f"Transcription failed: {response.text}")
                raise APIConnectionError(f"Transcription failed: {response.status_code}")
                
            result = response.json()
            text = result.get("text", "")
            logger.debug(f"Transcription result: {text}")
            return text
            
        except Exception as e:
            log_error(e, {"audio_path": audio_path})
            raise

    def set_system_prompt(self, prompt: str):
        logger.debug(f"System prompt set: {prompt}")
        self.system_prompt = prompt

    def call_api(self, system_message: str, user_message: str, images: Optional[List[Dict[str, str]]] = None, temperature: float = 0.2) -> str:
        """Call the LLM API and retrieve a response"""
        try:
            logger.debug(
                "API call preparation:\n"
                f"System Message: {system_message}\n"
                f"Temperature: {temperature}\n"
                f"Images included: {bool(images)}"
            )
            
            content = user_message
            if images:
                content = [{"type": "text", "text": user_message}]
                for img in images:
                    mime_type = img.get("mime_type", "image/jpeg")
                    data = img.get("data", "")
                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{data}"
                        }
                    })

            messages = [
                {"role": "user", "content": content}
            ]
            
            return self._retry_with_exponential_backoff(
                self.generate_response,
                messages,
                temperature
            )
            
        except Exception as e:
            log_error(e, {
                'system_message': system_message,
                'temperature': temperature
            })
            raise

    def generate_response(self, messages: List[Dict[str, Any]], temperature: float = 0.7) -> str:
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }

            payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": self.system_prompt}
                ] + messages,
                "temperature": temperature
            }

            logger.debug(
                "Response generation started:\n"
                f"Model: {self.model_name}\n"
                f"Temperature: {temperature}\n"
                f"Message Count: {len(messages)}"
            )

            if self.model_name.startswith("gpt-5"):
                # Use experimental/custom "Responses" endpoint based on openaiapi.md
                logger.info(f"Using experimental Responses API for model: {self.model_name}")
                
                # Extract input from messages
                # Join user messages for 'input' field
                # Use system prompt for 'instructions' field
                input_parts = []
                for msg in messages:
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    if role == "system":
                        continue # Skip system messages here, they go to instructions
                    
                    if isinstance(content, list):
                        text_parts = [p.get("text", "") for p in content if p.get("type") == "text"]
                        content = " ".join(text_parts)
                    input_parts.append(f"{content}")
                
                input_text = "\n".join(input_parts)

                payload = {
                    "model": self.model_name,
                    "input": input_text,
                    "instructions": self.system_prompt
                }
                
                result = self._make_api_request(headers, payload, url=f"{self.base_url}/v1/responses")
                
                # Parse complex response structure from openaiapi.md
                # output -> list -> find type='message' -> content -> list -> find type='output_text' -> text
                try:
                    if 'output' in result:
                        for item in result['output']:
                            if item.get('type') == 'message':
                                for content_part in item.get('content', []):
                                    if content_part.get('type') == 'output_text':
                                        response_content = content_part.get('text', '')
                                        logger.debug(f"Generated response: {response_content[:200]}...")
                                        return response_content
                            
                    # Fallback or error
                    logger.error(f"Unexpected response structure: {result}")
                    # Include a snippet of the result in the error to help debug
                    result_keys = list(result.keys()) if isinstance(result, dict) else "Not a dict"
                    result_snippet = str(result)[:1000]
                    raise APIResponseError(f"The AI response format was unexpected. Keys: {result_keys}. Response start: {result_snippet}")
                except (IndexError, AttributeError) as e:
                    logger.error(f"Error parsing response: {e}")
                    raise APIResponseError(f"Failed to parse the Responses API output: {e}. Keys: {list(result.keys()) if isinstance(result, dict) else 'NotDict'}")

            # Standard Chat Completions API
            result = self._make_api_request(headers, payload, url=f"{self.base_url}/v1/chat/completions")
            
            if not result.get('choices'):
                logger.error(f"Response missing choices field: {result}")
                raise APIResponseError("The AI could not generate a response.")
                
            response_content = result['choices'][0]['message']['content'].strip()
            logger.debug(f"Generated response: {response_content[:200]}...")
            
            return response_content
            
        except (KeyError, IndexError) as e:
            error_context = {
                'result': locals().get('result'),
                'model': self.model_name,
                'temperature': temperature
            }
            log_error(e, error_context)
            raise APIResponseError("The AI response is in an invalid format.")
        except Exception as e:
            error_context = {
                'model': self.model_name,
                'temperature': temperature,
                'message_count': len(messages)
            }
            log_error(e, error_context)
            # Raise the original error message if it's an APIConnectionError or similar, 
            # otherwise wrap it but keep the text.
            if isinstance(e, LLMProviderError):
                raise
            raise APIConnectionError(f"An unexpected error occurred: {str(e)}")

class GeminiProvider(LLMProvider):
    """Google Gemini API LLM provider"""
    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash-exp", temperature: float = 0.7):
        super().__init__()
        if not api_key:
            logger.error("API key not provided")
            raise InvalidAPIKeyError("API key was not provided.")
            
        # Handle comma-separated keys if necessary (logic from original base.py preserved?)
        # Original providers/base.py had logic for multiple keys.
        # Our providers.py version (the one we are writing) didn't show that in the quick view above?
        # Wait, Step 527 output shows "GeminiProvider" (Line 398).
        # Let's verify if providers.py GeminiProvider has the multi-key logic.
        # It does NOT seem to have the explicit key queue logic in the truncated view of `providers.py`?
        # Actually, let's checking Step 522 (original base.py). It has `self.api_keys = ...`.
        # Step 527 (providers.py). Let's check GeminiProvider there.
        # Lines 398-415. It accepts `api_key` and simple `self.api_key = api_key`.
        # THE OLD `base.py` HAD BETTER GEMINI SUPPORT (key rotation).
        # THE NEW `providers.py` (which I edited for OpenAI) seems lighter on Gemini?
        # OR maybe I didn't verify GeminiProvider in `providers.py`.
        
        # DECISION: I must PRESERVE the `GeminiProvider` from `base.py` (the robust one)
        # but replace `OpenAIProvider` with the one from `providers.py` (the one with transcription support).
        # AND I must ensure `LLMProvider` base class is compatible.
        
        # `base.py` LLMProvider has `thread_pool`, `retry_config` as object.
        # `providers.py` LLMProvider has `retry_config` as dict.
        # I should prefer the `base.py` implementation of `LLMProvider` if it's cleaner (dataclasses, etc).
        
        # REVISED PLAN:
        # Edit `providers/base.py` to:
        # 1. Update `OpenAIProvider` class with the new methods and `__init__` from `providers.py`.
        # 2. Keep `GeminiProvider` AS IS (it's better there).
        # 3. Keep `LLMProvider` AS IS (it uses Protocol and Dataclasses, better than `providers.py` dicts).
        
        pass
