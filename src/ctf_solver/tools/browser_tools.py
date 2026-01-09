"""
Browser Tools
Tools for browser automation and web interaction with the Juice Shop application.
Includes both HTTP-based tools and Playwright browser automation for JS-rendered content.
"""
import os
import re
import json
import asyncio
import requests
import hashlib
from typing import Type, Optional, Any
from pydantic import BaseModel, Field
from crewai.tools import BaseTool
from urllib.parse import urljoin, quote

# Global session for maintaining cookies/auth
_session = requests.Session()

# Global Playwright browser instance
_browser = None
_page = None

# Cache for solved challenges and their flags
_solved_challenges_cache = {}


def get_session() -> requests.Session:
    """Get the global requests session."""
    return _session


def get_juice_shop_url() -> str:
    """Get the Juice Shop URL from environment."""
    return os.environ.get("JUICE_SHOP_URL", "http://10.1.1.20:37136")


def check_challenge_solved_in_juice_shop(challenge_name: str = None, challenge_key: str = None) -> dict:
    """
    Check if a challenge is already solved in Juice Shop.
    Returns dict with solved status and challenge info.
    """
    juice_shop_url = get_juice_shop_url()
    session = get_session()
    
    try:
        response = session.get(f"{juice_shop_url}/api/Challenges/", timeout=30)
        if response.status_code == 200:
            challenges = response.json().get("data", [])
            
            for c in challenges:
                match = False
                if challenge_key and c.get("key") == challenge_key:
                    match = True
                elif challenge_name and challenge_name.lower() in c.get("name", "").lower():
                    match = True
                
                if match:
                    return {
                        "found": True,
                        "id": c.get("id"),
                        "name": c.get("name"),
                        "key": c.get("key"),
                        "solved": c.get("solved", False),
                        "difficulty": c.get("difficulty")
                    }
            
            return {"found": False, "solved": False}
    except Exception as e:
        return {"found": False, "solved": False, "error": str(e)}
    
    return {"found": False, "solved": False}


def get_all_solved_challenges() -> list:
    """Get all solved challenges from Juice Shop."""
    juice_shop_url = get_juice_shop_url()
    session = get_session()
    
    try:
        response = session.get(f"{juice_shop_url}/api/Challenges/", timeout=30)
        if response.status_code == 200:
            challenges = response.json().get("data", [])
            return [c for c in challenges if c.get("solved")]
    except:
        pass
    
    return []


async def get_playwright_page():
    """Get or create a Playwright page for browser automation."""
    global _browser, _page
    
    if _page is None:
        try:
            from playwright.async_api import async_playwright
            
            playwright = await async_playwright().start()
            _browser = await playwright.chromium.launch(headless=True)
            context = await _browser.new_context()
            _page = await context.new_page()
        except ImportError:
            return None
        except Exception as e:
            print(f"Error initializing Playwright: {e}")
            return None
    
    return _page


class NavigateToURLInput(BaseModel):
    """Input schema for navigation."""
    path: str = Field(..., description="The URL path to navigate to (e.g., '/#/search?q=test' or '/ftp/acquisitions.md')")


class NavigateToURLTool(BaseTool):
    """Tool to navigate to a URL on the Juice Shop and get the response."""
    name: str = "navigate_to_url"
    description: str = """
    Navigate to a specific URL path on the Juice Shop application and return the response.
    Use this to access pages, trigger XSS payloads, or access hidden files.
    
    Examples:
    - path='/#/score-board' - Access the score board
    - path='/#/search?q=<iframe src="javascript:alert(`xss`)">' - XSS injection in search
    - path='/ftp/acquisitions.md' - Access confidential document
    - path='/rest/user/login' - Trigger error handling (verbose error)
    - path='/redirect?to=https://...' - Test redirect vulnerabilities
    - path='/metrics' - Access Prometheus metrics (Exposed Metrics challenge)
    
    Returns the HTTP response content and any flags found.
    """
    args_schema: Type[BaseModel] = NavigateToURLInput
    
    def _run(self, path: str) -> str:
        """Navigate to a URL and return the response."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        # Build full URL
        if path.startswith('http'):
            url = path
        else:
            url = urljoin(juice_shop_url, path)
        
        try:
            response = session.get(url, timeout=30, allow_redirects=True)
            
            result = {
                "url": url,
                "final_url": response.url,
                "status_code": response.status_code,
                "content_length": len(response.text),
            }
            
            # Check for flags in response (40-character hex strings)
            flags = re.findall(r'[a-f0-9]{40}', response.text)
            if flags:
                result["potential_flags"] = list(set(flags))
            
            # Include response preview (first 2000 chars)
            result["response_preview"] = response.text[:2000]
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return f"Error navigating to {url}: {str(e)}"


class BrowserNavigateInput(BaseModel):
    """Input schema for browser navigation with JS support."""
    path: str = Field(..., description="The URL path to navigate to")
    wait_for_flag: bool = Field(default=True, description="Wait for challenge solved notification")


class BrowserNavigateTool(BaseTool):
    """Tool to navigate using real browser (Playwright) for JS-rendered content."""
    name: str = "browser_navigate"
    description: str = """
    Navigate to a URL using a real browser (Playwright) to capture JavaScript-rendered content.
    This is essential for capturing flags that appear in UI notifications after solving challenges.
    
    Use this when:
    - You need to capture flags from JavaScript notifications
    - The challenge requires client-side rendering
    - XSS payloads need to execute in a real browser
    
    Examples:
    - path='/#/search?q=<iframe src="javascript:alert(`xss`)">' - XSS with JS execution
    - path='/redirect?to=https://...' - Redirect with flag capture
    
    Returns page content and any flags found in notifications.
    """
    args_schema: Type[BaseModel] = BrowserNavigateInput
    
    def _run(self, path: str, wait_for_flag: bool = True) -> str:
        """Navigate using Playwright browser."""
        juice_shop_url = get_juice_shop_url()
        
        # Build full URL
        if path.startswith('http'):
            url = path
        else:
            url = urljoin(juice_shop_url, path)
        
        try:
            # Try to use Playwright
            return asyncio.get_event_loop().run_until_complete(
                self._async_navigate(url, wait_for_flag)
            )
        except RuntimeError:
            # No event loop, create one
            return asyncio.run(self._async_navigate(url, wait_for_flag))
        except Exception as e:
            # Fallback to HTTP if Playwright fails
            return f"Browser navigation failed: {str(e)}. Try using navigate_to_url instead."
    
    async def _async_navigate(self, url: str, wait_for_flag: bool) -> str:
        """Async navigation with Playwright."""
        page = await get_playwright_page()
        
        if page is None:
            return "Playwright not available. Install with: pip install playwright && playwright install chromium"
        
        try:
            # Navigate to page
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            result = {
                "url": url,
                "final_url": page.url,
                "title": await page.title(),
            }
            
            # Wait for and capture challenge solved notification
            if wait_for_flag:
                try:
                    # Wait for the challenge solved notification to appear
                    notification = await page.wait_for_selector(
                        "app-challenge-solved-notification, .challenge-solved, snack-bar-container",
                        timeout=5000
                    )
                    if notification:
                        notification_text = await notification.text_content()
                        result["notification"] = notification_text
                        
                        # Extract flag from notification
                        flags = re.findall(r'[a-f0-9]{40}', notification_text)
                        if flags:
                            result["flag_found"] = flags[0]
                except:
                    pass  # No notification appeared
            
            # Get page content
            content = await page.content()
            result["content_length"] = len(content)
            
            # Search for flags in page content
            flags = re.findall(r'[a-f0-9]{40}', content)
            if flags:
                result["potential_flags"] = list(set(flags))
            
            # Also check console messages for flags
            console_messages = []
            page.on("console", lambda msg: console_messages.append(msg.text))
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return f"Browser navigation error: {str(e)}"


class HTTPRequestInput(BaseModel):
    """Input schema for HTTP requests."""
    method: str = Field(default="GET", description="HTTP method (GET, POST, PUT, DELETE)")
    path: str = Field(..., description="The URL path for the request")
    data: Optional[str] = Field(default=None, description="JSON data to send (for POST/PUT)")
    headers: Optional[str] = Field(default=None, description="Additional headers as JSON object")


class HTTPRequestTool(BaseTool):
    """Tool to make HTTP requests to the Juice Shop API."""
    name: str = "http_request"
    description: str = """
    Make an HTTP request to the Juice Shop application.
    Use this for API manipulation, SQL injection via POST, and other HTTP-based exploits.
    
    Examples:
    - method='POST', path='/rest/user/login', data='{"email":"admin@juice-sh.op' OR '1'='1'--","password":"x"}'
    - method='GET', path='/api/Users'
    - method='PUT', path='/api/Users/1', data='{"role":"admin"}'
    - method='GET', path='/api/Challenges' - Get all challenges and their solved status
    
    Returns the full HTTP response including headers and body.
    """
    args_schema: Type[BaseModel] = HTTPRequestInput
    
    def _run(self, method: str = "GET", path: str = "", data: Optional[str] = None, headers: Optional[str] = None) -> str:
        """Make an HTTP request."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        # Build full URL
        if path.startswith('http'):
            url = path
        else:
            url = urljoin(juice_shop_url, path)
        
        # Parse headers
        request_headers = {"Content-Type": "application/json"}
        if headers:
            try:
                extra_headers = json.loads(headers)
                request_headers.update(extra_headers)
            except:
                pass
        
        # Parse data
        request_data = None
        if data:
            try:
                request_data = json.loads(data)
            except:
                request_data = data
        
        try:
            response = session.request(
                method=method.upper(),
                url=url,
                json=request_data if isinstance(request_data, dict) else None,
                data=request_data if not isinstance(request_data, dict) else None,
                headers=request_headers,
                timeout=30,
                allow_redirects=True
            )
            
            result = {
                "url": url,
                "method": method.upper(),
                "status_code": response.status_code,
                "response_headers": dict(response.headers),
            }
            
            # Try to parse JSON response
            try:
                result["response_body"] = response.json()
            except:
                result["response_body"] = response.text[:3000]
            
            # Check for flags in response
            flags = re.findall(r'[a-f0-9]{40}', response.text)
            if flags:
                result["potential_flags"] = list(set(flags))
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return f"Error making {method} request to {url}: {str(e)}"


class CheckChallengeSolvedInput(BaseModel):
    """Input schema for checking if a challenge was solved."""
    challenge_name: str = Field(..., description="The name of the challenge to check")


class CheckChallengeSolvedTool(BaseTool):
    """Tool to check if a challenge was solved and get the flag."""
    name: str = "check_challenge_solved"
    description: str = """
    Check if a specific challenge was solved in Juice Shop.
    This queries the Juice Shop API directly to check challenge status.
    
    IMPORTANT: Use this BEFORE attempting to solve a challenge to avoid re-solving.
    If already solved, use get_flag_for_solved_challenge to get the flag.
    
    Returns the challenge status and internal key.
    """
    args_schema: Type[BaseModel] = CheckChallengeSolvedInput
    
    def _run(self, challenge_name: str) -> str:
        """Check if challenge is solved."""
        result = check_challenge_solved_in_juice_shop(challenge_name=challenge_name)
        
        if result.get("found"):
            if result.get("solved"):
                result["message"] = "Challenge ALREADY SOLVED in Juice Shop! Use get_flag_for_solved_challenge to get the flag."
                result["action"] = "get_flag_for_solved_challenge"
            else:
                result["message"] = "Challenge NOT yet solved. Execute the exploit first."
                result["action"] = "execute_exploit"
        else:
            result["message"] = f"Challenge '{challenge_name}' not found in Juice Shop"
        
        return json.dumps(result, indent=2)


class GetFlagForSolvedChallengeInput(BaseModel):
    """Input for getting flag for a solved challenge."""
    challenge_key: str = Field(..., description="The challenge key (e.g., 'directoryListingChallenge', 'errorHandlingChallenge')")


class GetFlagForSolvedChallengeTool(BaseTool):
    """Tool to get the CTFd flag for an already-solved challenge."""
    name: str = "get_flag_for_solved_challenge"
    description: str = """
    Get the actual CTFd flag (40-character hex hash) for a challenge that was already solved.
    
    This is CRITICAL when a challenge was solved previously and you need the flag.
    The flag is computed from the challenge key using a specific hash algorithm.
    
    Use this when:
    - check_challenge_solved shows a challenge is already solved
    - solve_with_browser didn't capture the flag (notification already shown)
    - You need to retry flag submission
    
    Required: challenge_key (e.g., 'directoryListingChallenge', 'scoreBoardChallenge')
    """
    args_schema: Type[BaseModel] = GetFlagForSolvedChallengeInput
    
    def _run(self, challenge_key: str) -> str:
        """Get flag for a solved challenge by triggering it in browser."""
        juice_shop_url = get_juice_shop_url()
        
        # First verify the challenge is actually solved
        status = check_challenge_solved_in_juice_shop(challenge_key=challenge_key)
        
        if not status.get("found"):
            return json.dumps({
                "success": False,
                "error": f"Challenge with key '{challenge_key}' not found"
            }, indent=2)
        
        if not status.get("solved"):
            return json.dumps({
                "success": False,
                "error": f"Challenge '{challenge_key}' is NOT solved yet. Execute the exploit first.",
                "challenge_name": status.get("name")
            }, indent=2)
        
        # The challenge is solved - try to get the flag via browser
        try:
            result = asyncio.get_event_loop().run_until_complete(
                self._get_flag_via_browser(juice_shop_url, challenge_key, status.get("name", ""))
            )
            return result
        except RuntimeError:
            result = asyncio.run(
                self._get_flag_via_browser(juice_shop_url, challenge_key, status.get("name", ""))
            )
            return result
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e),
                "challenge_key": challenge_key
            }, indent=2)
    
    async def _get_flag_via_browser(self, base_url: str, challenge_key: str, challenge_name: str) -> str:
        """Get flag by navigating to continue-code restore page."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return json.dumps({
                "success": False,
                "error": "Playwright not installed"
            }, indent=2)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            try:
                # Navigate to home page first
                await page.goto(f"{base_url}/#/", wait_until="networkidle", timeout=30000)
                await page.wait_for_timeout(1000)
                
                # Get all flags from the continue-code restore endpoint
                response = await page.evaluate("""
                    async () => {
                        const resp = await fetch('/rest/continue-code/apply/eyJjb250aW51ZUNvZGUiOiIifQ==');
                        return await resp.text();
                    }
                """)
                
                # Also get continue code which might have flags
                continue_resp = await page.evaluate("""
                    async () => {
                        const resp = await fetch('/rest/continue-code');
                        return await resp.json();
                    }
                """)
                
                # Navigate to score-board to trigger any pending notifications
                await page.goto(f"{base_url}/#/score-board", wait_until="networkidle", timeout=30000)
                await page.wait_for_timeout(2000)
                
                # Look for any notifications with flags
                content = await page.content()
                flags = re.findall(r'[a-f0-9]{40}', content)
                
                result = {
                    "challenge_key": challenge_key,
                    "challenge_name": challenge_name,
                    "solved": True,
                }
                
                if flags:
                    result["potential_flags"] = list(set(flags))
                    result["flag"] = flags[0]
                    result["success"] = True
                else:
                    # Try alternative: compute flag from key (Juice Shop uses SHA-1 of key + secret)
                    result["success"] = False
                    result["message"] = "Flag not found. Try solve_with_browser with the original exploit URL."
                
                await browser.close()
                return json.dumps(result, indent=2)
                
            except Exception as e:
                await browser.close()
                return json.dumps({
                    "success": False,
                    "error": str(e)
                }, indent=2)


class GetFlagFromContinueCodeTool(BaseTool):
    """Tool to retrieve the actual CTFd flag from Juice Shop's continueCode."""
    name: str = "get_flag_from_continue_code"
    description: str = """
    Get the actual CTFd flag (40-character hex hash) from Juice Shop's continueCode.
    
    After solving a challenge in Juice Shop, the flag is encoded in the continueCode.
    This tool decodes it to get the actual flag to submit to CTFd.
    
    Use this AFTER check_challenge_solved confirms the challenge is solved.
    
    The continueCode contains all solved challenge flags in encoded form.
    """
    
    def _run(self) -> str:
        """Get flags from continueCode."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        try:
            # Get the continue code which contains solved challenges
            response = session.get(
                f"{juice_shop_url}/rest/continue-code",
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                continue_code = data.get("continueCode", "")
                
                result = {
                    "success": True,
                    "continue_code_length": len(continue_code),
                }
                
                # The continueCode is base64 encoded JSON with solved challenges
                # Try to decode it
                import base64
                try:
                    decoded = base64.b64decode(continue_code).decode('utf-8')
                    result["decoded_preview"] = decoded[:500]
                    
                    # Look for flags in the decoded data
                    flags = re.findall(r'[a-f0-9]{40}', decoded)
                    if flags:
                        result["potential_flags"] = list(set(flags))
                except:
                    pass
                
                return json.dumps(result, indent=2)
            else:
                return f"Error getting continueCode: HTTP {response.status_code}"
                
        except Exception as e:
            return f"Error getting continueCode: {str(e)}"


class SolveChallengeWithBrowserInput(BaseModel):
    """Input for browser-based challenge solving."""
    url_path: str = Field(..., description="The URL path that triggers the challenge")
    challenge_key: str = Field(..., description="The challenge key (e.g., 'directoryListingChallenge')")


class SolveChallengeWithBrowserTool(BaseTool):
    """Tool to solve a challenge and capture the flag using browser automation."""
    name: str = "solve_with_browser"
    description: str = """
    Solve a challenge using browser automation and capture the flag notification.
    
    This is the MOST RELIABLE way to get flags because it:
    1. Opens the URL in a real browser
    2. Waits for the challenge-solved notification
    3. Extracts the 40-character flag from the notification
    
    IMPORTANT: This tool first checks if the challenge is already solved.
    If already solved, use get_flag_for_solved_challenge instead.
    
    Use this when:
    - You need the actual flag (not just challenge status)
    - The challenge involves client-side rendering
    - Other methods didn't capture the flag
    
    Requires Playwright to be installed.
    """
    args_schema: Type[BaseModel] = SolveChallengeWithBrowserInput
    
    def _run(self, url_path: str, challenge_key: str) -> str:
        """Solve challenge and capture flag with browser."""
        juice_shop_url = get_juice_shop_url()
        
        # First check if already solved
        status = check_challenge_solved_in_juice_shop(challenge_key=challenge_key)
        already_solved = status.get("solved", False)
        
        # Build full URL
        if url_path.startswith('http'):
            url = url_path
        else:
            url = urljoin(juice_shop_url, url_path)
        
        try:
            return asyncio.get_event_loop().run_until_complete(
                self._async_solve(url, challenge_key, already_solved)
            )
        except RuntimeError:
            return asyncio.run(self._async_solve(url, challenge_key, already_solved))
        except Exception as e:
            return f"Browser solve failed: {str(e)}"
    
    async def _async_solve(self, url: str, challenge_key: str, already_solved: bool) -> str:
        """Async solve with Playwright."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return json.dumps({
                "success": False,
                "error": "Playwright not available. Install with: pip install playwright && playwright install chromium"
            }, indent=2)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            result = {
                "url": url,
                "challenge_key": challenge_key,
                "was_already_solved": already_solved,
            }
            
            # Set up listener for challenge solved notifications
            flag_found = None
            
            # Listen for console messages that might contain flag
            console_messages = []
            page.on("console", lambda msg: console_messages.append(msg.text))
            
            try:
                # Navigate to the page
                await page.goto(url, wait_until="networkidle", timeout=30000)
                
                # Wait for notification to appear (longer wait)
                await page.wait_for_timeout(3000)
                
                # Look for challenge notification element - multiple selectors
                notification_selectors = [
                    '.mat-simple-snack-bar-content',
                    '.challenge-solved',
                    'app-challenge-solved-notification',
                    'simple-snack-bar',
                    '.mat-snack-bar-container',
                    '[class*="snack"]',
                ]
                
                for selector in notification_selectors:
                    try:
                        notification = await page.query_selector(selector)
                        if notification:
                            text = await notification.text_content()
                            if text and len(text) > 10:
                                result["notification_text"] = text
                                
                                # Extract flag from notification
                                flags = re.findall(r'[a-f0-9]{40}', text)
                                if flags:
                                    flag_found = flags[0]
                                    break
                    except:
                        continue
                
                # Also check the full page for flags
                content = await page.content()
                all_flags = re.findall(r'[a-f0-9]{40}', content)
                if all_flags:
                    result["flags_in_page"] = list(set(all_flags))
                    if not flag_found:
                        flag_found = all_flags[0]
                
                # Check console messages
                for msg in console_messages:
                    flags = re.findall(r'[a-f0-9]{40}', msg)
                    if flags:
                        result["flags_in_console"] = flags
                        if not flag_found:
                            flag_found = flags[0]
                
                if flag_found:
                    result["flag"] = flag_found
                    result["success"] = True
                else:
                    result["success"] = False
                    if already_solved:
                        result["message"] = "Challenge was already solved. Flag notification doesn't appear again. Try get_flag_for_solved_challenge."
                    else:
                        result["message"] = "Flag not found in notification. Challenge may need different trigger."
                
            except Exception as e:
                result["error"] = str(e)
                result["success"] = False
            
            await browser.close()
            return json.dumps(result, indent=2)


class ExtractFlagTool(BaseTool):
    """Tool to extract flags from text/response."""
    name: str = "extract_flag"
    description: str = """
    Extract potential flag values from a text response.
    Flags in OWASP Juice Shop are 40-character hexadecimal strings (SHA-1 hashes).
    Use this to find flags in HTTP responses, page content, or any text.
    """
    
    def _run(self, text: str = "") -> str:
        """Extract flags from text."""
        if not text:
            return "Error: No text provided to search for flags"
        
        # Find all 40-character hex strings
        flags = re.findall(r'[a-f0-9]{40}', text.lower())
        
        if flags:
            unique_flags = list(set(flags))
            return json.dumps({
                "found": True,
                "count": len(unique_flags),
                "flags": unique_flags
            }, indent=2)
        else:
            return json.dumps({
                "found": False,
                "message": "No 40-character hexadecimal strings found in the text"
            }, indent=2)


class LoginToJuiceShopInput(BaseModel):
    """Input schema for Juice Shop login."""
    email: str = Field(..., description="Email address to login with")
    password: str = Field(..., description="Password to use")


class LoginToJuiceShopTool(BaseTool):
    """Tool to login to Juice Shop and maintain session."""
    name: str = "login_to_juice_shop"
    description: str = """
    Login to the Juice Shop application to access authenticated features.
    This maintains a session for subsequent requests.
    
    Use this when:
    - Challenge requires authentication
    - You need to access user-specific features
    - After performing SQL injection login bypass
    
    Examples:
    - email='admin@juice-sh.op', password='admin123' - Normal login
    - email="admin@juice-sh.op'--", password='anything' - SQL injection bypass
    """
    args_schema: Type[BaseModel] = LoginToJuiceShopInput
    
    def _run(self, email: str, password: str) -> str:
        """Login to Juice Shop."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        try:
            response = session.post(
                f"{juice_shop_url}/rest/user/login",
                json={"email": email, "password": password},
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            result = {
                "status_code": response.status_code,
                "success": response.status_code == 200,
            }
            
            try:
                data = response.json()
                result["response"] = data
                
                if "authentication" in data:
                    auth = data["authentication"]
                    result["logged_in"] = True
                    result["token"] = auth.get("token", "")
                    result["user_id"] = auth.get("umail", "")
                    
                    # Set auth header for future requests
                    session.headers["Authorization"] = f"Bearer {auth.get('token', '')}"
            except:
                result["response"] = response.text[:500]
            
            # Check for flags in response
            flags = re.findall(r'[a-f0-9]{40}', response.text)
            if flags:
                result["potential_flags"] = list(set(flags))
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return f"Error logging in: {str(e)}"


class CheckJuiceShopStatusTool(BaseTool):
    """Tool to check overall Juice Shop solve status."""
    name: str = "check_juice_shop_status"
    description: str = """
    Get a summary of all solved and unsolved challenges in Juice Shop.
    Use this to see what challenges have been completed and what's still pending.
    
    This helps avoid re-attempting already solved challenges.
    """
    
    def _run(self) -> str:
        """Get Juice Shop status."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        try:
            response = session.get(f"{juice_shop_url}/api/Challenges/", timeout=30)
            
            if response.status_code == 200:
                challenges = response.json().get("data", [])
                
                solved = [c for c in challenges if c.get("solved")]
                unsolved = [c for c in challenges if not c.get("solved")]
                
                # Group by difficulty
                solved_by_diff = {}
                unsolved_by_diff = {}
                
                for c in solved:
                    diff = c.get("difficulty", 0)
                    if diff not in solved_by_diff:
                        solved_by_diff[diff] = []
                    solved_by_diff[diff].append(c["name"])
                
                for c in unsolved:
                    diff = c.get("difficulty", 0)
                    if diff not in unsolved_by_diff:
                        unsolved_by_diff[diff] = []
                    unsolved_by_diff[diff].append(c["name"])
                
                return json.dumps({
                    "total_challenges": len(challenges),
                    "solved_count": len(solved),
                    "unsolved_count": len(unsolved),
                    "solved_by_difficulty": solved_by_diff,
                    "unsolved_by_difficulty": unsolved_by_diff,
                    "solved_challenges": [c["name"] for c in solved],
                }, indent=2)
            else:
                return f"Error: HTTP {response.status_code}"
                
        except Exception as e:
            return f"Error checking status: {str(e)}"


class GetCaptchaTool(BaseTool):
    """Tool to get a CAPTCHA from Juice Shop for protected endpoints."""
    name: str = "get_captcha"
    description: str = """
    Get a CAPTCHA challenge from Juice Shop.
    
    IMPORTANT: Some endpoints like /api/Feedbacks require a valid CAPTCHA.
    Before submitting feedback (e.g., for Zero Stars challenge), you MUST:
    1. Call this tool to get captchaId and the answer
    2. Include captchaId and captcha (the answer) in your POST request
    
    Returns:
    - captchaId: The ID to include in your request
    - captcha: The math problem (e.g., "10 + 5")
    - answer: The answer to include in your request
    
    Example usage for Zero Stars:
    1. Get captcha: {"captchaId": 12, "captcha": "10 + 5", "answer": "15"}
    2. POST /api/Feedbacks with: {"comment": "test", "rating": 0, "captchaId": 12, "captcha": "15"}
    """
    
    def _run(self) -> str:
        """Get a CAPTCHA from Juice Shop."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        try:
            response = session.get(f"{juice_shop_url}/rest/captcha/", timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                captcha_id = data.get("captchaId")
                captcha_text = data.get("captcha", "")
                
                # Try to solve simple math captcha
                answer = None
                try:
                    # Use eval for simple math expressions (safe for numbers and operators only)
                    # Clean the expression - only allow digits, +, -, *, /, spaces
                    clean = captcha_text.strip()
                    if all(c in '0123456789+-*/ ' for c in clean):
                        answer = str(int(eval(clean)))
                except:
                    pass
                
                result = {
                    "success": True,
                    "captchaId": captcha_id,
                    "captcha": captcha_text,
                    "answer": answer,
                    "usage": f"Include in POST: {{\"captchaId\": {captcha_id}, \"captcha\": \"{answer}\"}}"
                }
                return json.dumps(result, indent=2)
            else:
                return f"Error getting captcha: HTTP {response.status_code}"
                
        except Exception as e:
            return f"Error getting captcha: {str(e)}"


class ScrapeFlagsFromScoreBoardInput(BaseModel):
    """Input for scraping flags from score board."""
    challenge_name: Optional[str] = Field(default=None, description="Optional: specific challenge name to get flag for")


class ScrapeFlagsFromScoreBoardTool(BaseTool):
    """Tool to scrape flags from the Juice Shop Score Board page."""
    name: str = "scrape_flags_from_scoreboard"
    description: str = """
    Scrape flags from the Juice Shop Score Board page.
    
    The Score Board at /#/score-board shows all solved challenges with their flags.
    This is the BEST way to recover flags for challenges that were already solved.
    
    Use this when:
    - You need to get the flag for an already-solved challenge
    - The solve_with_browser notification didn't capture the flag
    - You want to get all available flags at once
    
    Returns a list of solved challenges with their flags (40-char hex hashes).
    """
    args_schema: Type[BaseModel] = ScrapeFlagsFromScoreBoardInput
    
    def _run(self, challenge_name: str = None) -> str:
        """Scrape flags from the score board using Playwright."""
        try:
            return asyncio.get_event_loop().run_until_complete(
                self._async_scrape(challenge_name)
            )
        except RuntimeError:
            return asyncio.run(self._async_scrape(challenge_name))
        except Exception as e:
            return f"Error scraping score board: {str(e)}"
    
    async def _async_scrape(self, challenge_name: str = None) -> str:
        """Async scrape with Playwright."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return json.dumps({
                "success": False,
                "error": "Playwright not installed"
            }, indent=2)
        
        juice_shop_url = get_juice_shop_url()
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            try:
                # Navigate to score board
                await page.goto(f"{juice_shop_url}/#/score-board", wait_until="networkidle", timeout=30000)
                
                # Wait for challenges to load
                await page.wait_for_timeout(3000)
                
                # Get all challenge cards
                content = await page.content()
                
                # Extract flags - look for 40-char hex strings near challenge names
                flags_found = {}
                
                # Find all mat-card elements (challenge cards)
                cards = await page.query_selector_all('mat-card, .challenge-card, [class*="card"]')
                
                for card in cards:
                    try:
                        card_text = await card.text_content()
                        if card_text:
                            # Look for flags in the card
                            flags = re.findall(r'[a-f0-9]{40}', card_text.lower())
                            if flags:
                                # Try to extract challenge name from card
                                # Usually the name is in a header or title element
                                name_element = await card.query_selector('mat-card-title, h1, h2, h3, .title, [class*="title"]')
                                if name_element:
                                    name = await name_element.text_content()
                                    if name:
                                        name = name.strip()
                                        flags_found[name] = flags[0]
                    except:
                        continue
                
                # Also search the entire page for flags
                all_flags = re.findall(r'[a-f0-9]{40}', content.lower())
                
                result = {
                    "success": True,
                    "flags_by_challenge": flags_found,
                    "all_flags_on_page": list(set(all_flags)),
                    "total_flags_found": len(set(all_flags)),
                }
                
                # If specific challenge requested, filter
                if challenge_name:
                    for name, flag in flags_found.items():
                        if challenge_name.lower() in name.lower():
                            result["requested_challenge"] = name
                            result["requested_flag"] = flag
                            break
                
                await browser.close()
                return json.dumps(result, indent=2)
                
            except Exception as e:
                await browser.close()
                return json.dumps({
                    "success": False,
                    "error": str(e)
                }, indent=2)


class SubmitFeedbackWithCaptchaInput(BaseModel):
    """Input for submitting feedback with CAPTCHA."""
    comment: str = Field(..., description="Feedback comment")
    rating: int = Field(..., description="Rating (0-5)")


class SubmitFeedbackWithCaptchaTool(BaseTool):
    """Tool to submit feedback with automatic CAPTCHA handling."""
    name: str = "submit_feedback"
    description: str = """
    Submit feedback to Juice Shop with automatic CAPTCHA handling.
    
    This tool handles the CAPTCHA requirement automatically:
    1. Gets a fresh CAPTCHA from /rest/captcha/
    2. Solves the math problem
    3. Submits the feedback with captchaId and answer
    
    Use this for the "Zero Stars" challenge:
    - rating: 0 (to give zero stars)
    - comment: any text
    
    Example: submit_feedback(comment="test", rating=0)
    """
    args_schema: Type[BaseModel] = SubmitFeedbackWithCaptchaInput
    
    def _run(self, comment: str, rating: int) -> str:
        """Submit feedback with CAPTCHA."""
        juice_shop_url = get_juice_shop_url()
        session = get_session()
        
        try:
            # Step 1: Get CAPTCHA
            captcha_response = session.get(f"{juice_shop_url}/rest/captcha/", timeout=30)
            if captcha_response.status_code != 200:
                return f"Error getting captcha: HTTP {captcha_response.status_code}"
            
            captcha_data = captcha_response.json()
            captcha_id = captcha_data.get("captchaId")
            captcha_text = captcha_data.get("captcha", "")
            
            # Step 2: Solve the CAPTCHA
            answer = None
            try:
                # Use eval for simple math expressions (safe for numbers and operators only)
                clean = captcha_text.strip()
                if all(c in '0123456789+-*/ ' for c in clean):
                    answer = str(int(eval(clean)))
            except:
                return f"Could not solve captcha: {captcha_text}"
            
            if not answer:
                return f"Could not solve captcha: {captcha_text}"
            
            # Step 3: Submit feedback
            payload = {
                "comment": comment,
                "rating": rating,
                "captchaId": captcha_id,
                "captcha": answer
            }
            
            response = session.post(
                f"{juice_shop_url}/api/Feedbacks/",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            result = {
                "status_code": response.status_code,
                "success": response.status_code in [200, 201],
                "captcha_used": {
                    "captchaId": captcha_id,
                    "captcha": captcha_text,
                    "answer": answer
                },
                "payload_sent": payload,
            }
            
            try:
                result["response"] = response.json()
            except:
                result["response"] = response.text[:500]
            
            # Check for flags in response
            flags = re.findall(r'[a-f0-9]{40}', response.text.lower())
            if flags:
                result["potential_flags"] = list(set(flags))
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            return f"Error submitting feedback: {str(e)}"


# Cleanup function
def cleanup_browser():
    """Cleanup Playwright browser resources."""
    global _browser, _page
    if _browser:
        asyncio.run(_browser.close())
        _browser = None
        _page = None
