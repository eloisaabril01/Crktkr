from flask import Flask, render_template, request, session, redirect, url_for, jsonify
import os
import random
import string
import time
import logging
from typing import Optional, Dict, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

try:
    from curl_cffi import requests as curl_requests
except ImportError:
    import requests as curl_requests

try:
    import names
except ImportError:
    names = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder='../templates', static_folder='../static')
app.secret_key = os.environ.get('SECRET_KEY', 'instagram-creator-secret-key-change-in-production')


class ResponseStatus(Enum):
    SUCCESS = "ok"
    FAILURE = "fail"
    ACCOUNT_CREATED = "account_created"


@dataclass
class AccountCredentials:
    username: str
    password: str
    phone: str
    session_id: str
    csrf_token: str
    ds_user_id: str
    ig_did: str
    rur: str
    mid: str
    datr: str

    def to_dict(self):
        return asdict(self)


class InstagramAccountCreator:
    BASE_URL = "https://www.instagram.com"
    API_BASE_URL = f"{BASE_URL}/api/v1"

    def __init__(self, country: str = 'US', language: str = 'en'):
        self.country = country
        self.language = language
        self.session = curl_requests.Session()
        if hasattr(self.session, 'impersonate'):
            self.session.impersonate = 'chrome110'
        self.headers = None
        self.user_agent = None

    def _generate_user_agent(self) -> str:
        android_version = random.randint(9, 13)
        device_code = ''.join(random.choices(string.ascii_uppercase, k=3))
        device_number = random.randint(111, 999)
        return f'Mozilla/5.0 (Linux; Android {android_version}; {device_code}{device_number}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Mobile Safari/537.36'

    def _extract_value_from_html(self, html: str, start_marker: str, end_marker: str) -> Optional[str]:
        try:
            start_index = html.index(start_marker) + len(start_marker)
            end_index = html.index(end_marker, start_index)
            return html[start_index:end_index]
        except (ValueError, IndexError):
            return None

    def generate_headers(self) -> Dict[str, str]:
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                if attempt > 0:
                    time.sleep(random.uniform(5, 10))
                
                self.user_agent = self._generate_user_agent()
                time.sleep(random.uniform(1, 3))

                initial_response = self.session.get(
                    self.BASE_URL,
                    headers={'user-agent': self.user_agent},
                    timeout=30
                )

                js_datr = initial_response.cookies.get('datr')
                csrf_token = initial_response.cookies.get('csrftoken')
                ig_did = initial_response.cookies.get('ig_did')
                mid = self._extract_value_from_html(initial_response.text, '{"mid":{"value":"', '",')

                if not all([js_datr, csrf_token, ig_did, mid]):
                    raise ValueError("Failed to extract required values")

                headers_step1 = {
                    'authority': 'www.instagram.com',
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                    'accept-language': f'{self.language}-{self.country},en;q=0.9',
                    'cookie': f'dpr=3; csrftoken={csrf_token}; mid={mid}; ig_nrcb=1; ig_did={ig_did}; datr={js_datr}',
                    'user-agent': self.user_agent,
                }

                secondary_response = self.session.get(self.BASE_URL, headers=headers_step1, timeout=30)
                app_id = self._extract_value_from_html(secondary_response.text, 'APP_ID":"', '"')
                rollout_hash = self._extract_value_from_html(secondary_response.text, 'rollout_hash":"', '"')

                if not all([app_id, rollout_hash]):
                    raise ValueError("Failed to extract app ID or rollout hash")

                self.headers = {
                    'authority': 'www.instagram.com',
                    'accept': '*/*',
                    'accept-language': f'{self.language}-{self.country},en;q=0.9',
                    'content-type': 'application/x-www-form-urlencoded',
                    'cookie': f'dpr=3; csrftoken={csrf_token}; mid={mid}; ig_nrcb=1; ig_did={ig_did}; datr={js_datr}',
                    'origin': self.BASE_URL,
                    'referer': f'{self.BASE_URL}/accounts/signup/phone/',
                    'user-agent': self.user_agent,
                    'x-csrftoken': csrf_token,
                    'x-ig-app-id': app_id,
                    'x-ig-www-claim': '0',
                    'x-instagram-ajax': rollout_hash,
                    'x-requested-with': 'XMLHttpRequest',
                    'x-web-device-id': ig_did,
                }
                return self.headers
            except Exception as e:
                logger.error(f"Header generation attempt {attempt + 1} failed: {e}")
                if attempt == max_attempts - 1:
                    raise
        return {}

    def _extract_device_id_from_headers(self) -> str:
        return self.headers['cookie'].split('mid=')[1].split(';')[0]

    def send_verification_sms(self, phone_number: str) -> Tuple[bool, str]:
        if not self.headers:
            return False, "Headers not generated"
        try:
            device_id = self._extract_device_id_from_headers()
            data = {'device_id': device_id, 'phone_number': phone_number}
            response = self.session.post(
                f'{self.API_BASE_URL}/accounts/send_verify_sms/',
                headers=self.headers,
                data=data,
                timeout=30
            )
            if '"sms_sent":true' in response.text or 'ok' in response.text.lower():
                return True, "SMS sent successfully"
            return False, f"Failed to send SMS: {response.text[:200]}"
        except Exception as e:
            return False, str(e)

    def validate_sms_code(self, phone_number: str, code: str) -> Tuple[Optional[str], str]:
        if not self.headers:
            return None, "Headers not generated"
        try:
            headers = self.headers.copy()
            headers['referer'] = f'{self.BASE_URL}/accounts/signup/phoneConfirmation/'
            device_id = self._extract_device_id_from_headers()
            data = {'code': code, 'device_id': device_id, 'phone_number': phone_number}
            response = self.session.post(
                f'{self.API_BASE_URL}/accounts/check_confirmation_code/',
                headers=headers,
                data=data,
                timeout=30
            )
            response_json = response.json()
            if response_json.get('status') == ResponseStatus.SUCCESS.value:
                return response_json.get('signup_code'), "Code validated"
            return None, f"Invalid code: {response.text[:200]}"
        except Exception as e:
            return None, str(e)

    def get_username_suggestion(self, name: str, email: str) -> Optional[str]:
        if not self.headers:
            return None
        try:
            headers = self.headers.copy()
            headers['referer'] = f'{self.BASE_URL}/accounts/signup/birthday/'
            name_with_suffix = f"{name}{random.randint(1, 99)}"
            data = {'email': email, 'name': name_with_suffix}
            response = self.session.post(
                f'{self.API_BASE_URL}/web/accounts/username_suggestions/',
                headers=headers,
                data=data,
                timeout=30
            )
            response_json = response.json()
            if response_json.get('status') == ResponseStatus.SUCCESS.value:
                suggestions = response_json.get('suggestions', [])
                if suggestions:
                    return random.choice(suggestions)
        except Exception:
            pass
        return f"user_{random.randint(100000, 999999)}"

    def create_account(self, phone_number: str, signup_code: str) -> Tuple[Optional[AccountCredentials], str]:
        if not self.headers:
            return None, "Headers not generated"
        try:
            if names:
                first_name = names.get_first_name()
            else:
                first_name = f"User{random.randint(100, 999)}"
            
            username = self.get_username_suggestion(first_name, f"{phone_number}@phone.com")
            password = f"{first_name.strip()}@{random.randint(111, 999)}"
            month, day, year = random.randint(1, 12), random.randint(1, 28), random.randint(1990, 2001)

            headers = self.headers.copy()
            headers['referer'] = f'{self.BASE_URL}/accounts/signup/username/'

            data = {
                'enc_password': f'#PWD_INSTAGRAM_BROWSER:0:{round(time.time())}:{password}',
                'phone_number': phone_number,
                'username': username,
                'first_name': first_name,
                'month': month,
                'day': day,
                'year': year,
                'client_id': self._extract_device_id_from_headers(),
                'seamless_login_enabled': '1',
                'tos_version': 'row',
                'force_sign_up_code': signup_code,
            }

            response = self.session.post(
                f'{self.API_BASE_URL}/web/accounts/web_create_ajax/',
                headers=headers,
                data=data,
                timeout=30
            )

            if f'"{ResponseStatus.ACCOUNT_CREATED.value}":true' in response.text:
                credentials = AccountCredentials(
                    username=username,
                    password=password,
                    phone=phone_number,
                    session_id=response.cookies.get('sessionid', ''),
                    csrf_token=response.cookies.get('csrftoken', ''),
                    ds_user_id=response.cookies.get('ds_user_id', ''),
                    ig_did=response.cookies.get('ig_did', ''),
                    rur=response.cookies.get('rur', ''),
                    mid=self._extract_device_id_from_headers(),
                    datr=self.headers['cookie'].split('datr=')[1].split(';')[0] if 'datr=' in self.headers['cookie'] else ''
                )
                return credentials, "Account created successfully"
            return None, f"Account creation failed: {response.text[:300]}"
        except Exception as e:
            return None, str(e)


creator_sessions = {}


@app.route('/')
def index():
    session.clear()
    return render_template('index.html')


@app.route('/send-otp', methods=['POST'])
def send_otp():
    phone = request.form.get('phone', '').strip()
    if not phone:
        return jsonify({'success': False, 'message': 'Phone number is required'})
    
    if not phone.startswith('+'):
        phone = '+' + phone
    
    try:
        creator = InstagramAccountCreator()
        creator.generate_headers()
        
        session_id = f"session_{random.randint(100000, 999999)}"
        creator_sessions[session_id] = {
            'creator': creator,
            'phone': phone,
            'headers': creator.headers
        }
        
        success, message = creator.send_verification_sms(phone)
        
        if success:
            session['session_id'] = session_id
            session['phone'] = phone
            return jsonify({'success': True, 'message': 'OTP sent successfully'})
        else:
            return jsonify({'success': False, 'message': message})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/verify')
def verify_page():
    if 'phone' not in session:
        return redirect(url_for('index'))
    return render_template('verify.html', phone=session.get('phone'))


@app.route('/verify-otp', methods=['POST'])
def verify_otp():
    otp = request.form.get('otp', '').strip()
    session_id = session.get('session_id')
    phone = session.get('phone')
    
    if not otp or not session_id or not phone:
        return jsonify({'success': False, 'message': 'Missing required data'})
    
    if session_id not in creator_sessions:
        return jsonify({'success': False, 'message': 'Session expired, please start over'})
    
    try:
        creator_data = creator_sessions[session_id]
        creator = creator_data['creator']
        
        signup_code, message = creator.validate_sms_code(phone, otp)
        
        if not signup_code:
            return jsonify({'success': False, 'message': message})
        
        credentials, create_message = creator.create_account(phone, signup_code)
        
        if credentials:
            session['credentials'] = credentials.to_dict()
            del creator_sessions[session_id]
            return jsonify({'success': True, 'message': 'Account created!'})
        else:
            return jsonify({'success': False, 'message': create_message})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/success')
def success_page():
    credentials = session.get('credentials')
    if not credentials:
        return redirect(url_for('index'))
    return render_template('success.html', credentials=credentials)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
