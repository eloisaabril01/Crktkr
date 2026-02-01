# Instagram Account Creator

## Overview
A Python CLI tool for automating Instagram account creation. This is a command-line application that runs in the console.

## Project Structure
- `main.py` - Main script containing the InstagramAccountCreator class and CLI interface

## Technology Stack
- **Language**: Python 3.12
- **Dependencies**:
  - `names` - Random name generation
  - `curl_cffi` - HTTP requests with browser impersonation

## Running the Application
Run `python main.py` in the console. The script will:
1. Prompt for an email address
2. Send a verification email to that address
3. Prompt for the verification code
4. Create the Instagram account
5. Display and optionally save the credentials

## Configuration
The script uses random country/language pairs by default but can be configured:
```python
creator = InstagramAccountCreator(country='US', language='en')
```

## Output
Account credentials are displayed in the console and can optionally be saved to `instagram_<username>.txt`.
