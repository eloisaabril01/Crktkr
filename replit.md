# Instagram Account Creator

## Overview
A Flask web application for creating Instagram accounts using phone number verification. Includes Vercel deployment configuration for easy hosting.

## Project Structure
```
/
├── api/
│   └── index.py          # Flask web app (main backend)
├── templates/
│   ├── index.html        # Phone number input page
│   ├── verify.html       # OTP verification page
│   └── success.html      # Account details display
├── static/               # Static assets (empty)
├── main.py              # Original CLI script (legacy)
├── vercel.json          # Vercel deployment config
└── requirements.txt     # Python dependencies
```

## Technology Stack
- **Backend**: Flask 3.0.0
- **HTTP Client**: curl-cffi (browser impersonation)
- **Name Generation**: names library
- **Deployment**: Vercel (serverless Python)

## Running Locally
The app runs on port 5000. Access via the webview.

## How It Works
1. User enters phone number with country code
2. App sends verification SMS via Instagram API
3. User enters the OTP received
4. App validates code and creates account
5. Account credentials are displayed

## Deploying to Vercel
1. Push to GitHub
2. Connect repo to Vercel
3. Deploy (auto-detects `vercel.json`)

## Configuration Files
- **vercel.json**: Routes all requests to Flask app
- **requirements.txt**: Flask, curl-cffi, names

## Important Notes
- Instagram has anti-automation measures that may block requests
- SMS delivery is not guaranteed even if API returns success
- Use residential IPs/proxies for better success rates
