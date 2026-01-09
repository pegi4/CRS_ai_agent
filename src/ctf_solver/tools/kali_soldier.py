"""
Kali Soldier - Docker SDK Integration
Provides agents with FULL access to Kali Linux tools via Docker container.
The agent has complete freedom to use any tool, write scripts, and execute them.
"""
import os
import json
import subprocess
import signal
from typing import Type, Optional, List
from pydantic import BaseModel, Field
from crewai.tools import BaseTool

# Docker container configuration
KALI_IMAGE = "kalilinux/kali-rolling"
CONTAINER_NAME = "ctf_kali_soldier"

# Default timeout - short to prevent hanging
DEFAULT_TIMEOUT = 60


class KaliSoldier:
    """
    Manages a Kali Linux Docker container for running security tools.
    Agent has FULL access to all tools and can write/execute scripts.
    """
    _instance = None
    _container_running = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @property
    def juice_shop_url(self) -> str:
        return os.environ.get("JUICE_SHOP_URL", "http://10.1.1.20:37136")
    
    @property
    def juice_shop_host(self) -> str:
        """Extract host:port from URL."""
        url = self.juice_shop_url
        return url.replace("http://", "").replace("https://", "")
    
    def _run_docker_cmd(self, cmd: List[str], capture_output: bool = True, timeout: int = 60) -> dict:
        """Run a docker command with strict timeout."""
        try:
            result = subprocess.run(
                cmd,
                capture_output=capture_output,
                text=True,
                timeout=timeout
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }
        except subprocess.TimeoutExpired:
            # Try to kill any hanging process
            try:
                subprocess.run(["docker", "exec", CONTAINER_NAME, "pkill", "-9", "-f", "sqlmap"], timeout=5)
            except:
                pass
            return {"success": False, "error": f"Command timed out after {timeout}s. Process killed."}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def ensure_container_running(self) -> dict:
        """Ensure the Kali container is running."""
        # Check if container exists
        check = self._run_docker_cmd(["docker", "ps", "-a", "--filter", f"name={CONTAINER_NAME}", "--format", "{{.Status}}"])
        
        if check["success"] and check["stdout"].strip():
            status = check["stdout"].strip()
            if "Up" in status:
                self._container_running = True
                return {"success": True, "status": "already_running"}
            else:
                # Start existing container
                start = self._run_docker_cmd(["docker", "start", CONTAINER_NAME])
                if start["success"]:
                    self._container_running = True
                    return {"success": True, "status": "started"}
                return {"success": False, "error": f"Failed to start container: {start.get('stderr', '')}"}
        
        # Create and start new container
        create = self._run_docker_cmd([
            "docker", "run", "-d",
            "--name", CONTAINER_NAME,
            "--network", "host",  # Use host network to access Juice Shop
            "-v", "/tmp/kali_scripts:/scripts",  # Mount for scripts
            KALI_IMAGE,
            "tail", "-f", "/dev/null"  # Keep container running
        ], timeout=120)
        
        if create["success"]:
            self._container_running = True
            # Install common tools
            self.exec_command("apt-get update && apt-get install -y sqlmap nmap curl wget python3 python3-pip netcat-traditional jq", timeout=180)
            self.exec_command("pip3 install requests", timeout=60)
            return {"success": True, "status": "created"}
        
        return {"success": False, "error": f"Failed to create container: {create.get('stderr', '')}"}
    
    def exec_command(self, command: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
        """Execute a command inside the Kali container."""
        if not self._container_running:
            setup = self.ensure_container_running()
            if not setup["success"]:
                return setup
        
        try:
            result = subprocess.run(
                ["docker", "exec", CONTAINER_NAME, "bash", "-c", command],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "command": command,
                "returncode": result.returncode
            }
        except subprocess.TimeoutExpired:
            # Kill any hanging process in container
            try:
                subprocess.run(["docker", "exec", CONTAINER_NAME, "pkill", "-9", "-f", command[:20]], timeout=5)
            except:
                pass
            return {"success": False, "error": f"Command timed out after {timeout}s. Use shorter timeout or simpler command.", "command": command}
        except Exception as e:
            return {"success": False, "error": str(e), "command": command}
    
    def write_script(self, filename: str, content: str) -> dict:
        """Write a script file to the container."""
        # Escape content for bash
        escaped_content = content.replace("'", "'\"'\"'")
        cmd = f"cat > /tmp/{filename} << 'SCRIPT_EOF'\n{content}\nSCRIPT_EOF"
        result = self.exec_command(cmd)
        if result["success"]:
            self.exec_command(f"chmod +x /tmp/{filename}")
        return result
    
    def run_script(self, filename: str, interpreter: str = "python3", timeout: int = 120) -> dict:
        """Run a script in the container."""
        return self.exec_command(f"{interpreter} /tmp/{filename}", timeout=timeout)
    
    def cleanup(self):
        """Stop and remove the container."""
        self._run_docker_cmd(["docker", "stop", CONTAINER_NAME])
        self._run_docker_cmd(["docker", "rm", CONTAINER_NAME])
        self._container_running = False


# Singleton
_soldier = None

def get_kali_soldier() -> KaliSoldier:
    global _soldier
    if _soldier is None:
        _soldier = KaliSoldier()
    return _soldier


# ============== TOOLS ==============

class KaliCommandInput(BaseModel):
    """Input for Kali command execution."""
    command: str = Field(..., description="Bash command to execute in Kali container")
    timeout: int = Field(default=60, description="Timeout in seconds (default 60, max 180)")


class KaliExecTool(BaseTool):
    """
    Execute ANY command in a Kali Linux Docker container.
    Full access to all Kali tools - no restrictions.
    """
    name: str = "kali_exec"
    description: str = """
    Execute ANY command in a Kali Linux Docker container.
    
    You have FULL access to Kali Linux. Use any tool you need:
    - sqlmap, nmap, curl, wget, python3, nc, etc.
    - Write and execute custom scripts
    - Chain commands with pipes and redirects
    
    Target Juice Shop: http://10.1.1.20:37136
    
    Examples:
    - Simple curl: command="curl -s http://10.1.1.20:37136/api/Products"
    - SQL injection: command="curl -s 'http://10.1.1.20:37136/rest/products/search?q=test%27))--'"
    - Check response: command="curl -s http://10.1.1.20:37136/api/Challenges | jq '.data[] | select(.solved==true) | .name'"
    
    ⚠️ IMPORTANT:
    - Default timeout is 60s. Set timeout=120 for slower operations.
    - AVOID sqlmap --tables or --dump without filters (takes too long!)
    - For sqlmap, use quick checks: sqlmap -u URL --batch --dbs (timeout 60s max)
    - Prefer direct curl/wget over sqlmap when possible
    """
    args_schema: Type[BaseModel] = KaliCommandInput
    
    def _run(self, command: str, timeout: int = 60) -> str:
        # Cap timeout at 180 seconds to prevent hanging
        timeout = min(timeout, 180)
        
        soldier = get_kali_soldier()
        result = soldier.exec_command(command, timeout)
        
        # Truncate large outputs to prevent LLM context overflow
        max_output_size = 2500
        if result.get("stdout") and len(result["stdout"]) > max_output_size:
            original_size = len(result["stdout"])
            result["stdout"] = result["stdout"][:max_output_size] + f"\n... (truncated from {original_size} chars)"
            result["note"] = "Output truncated. Use grep/jq/head to filter output."
        
        if result.get("stderr") and len(result["stderr"]) > 1000:
            original_size = len(result["stderr"])
            result["stderr"] = result["stderr"][:1000] + f"\n... (truncated)"
        
        return json.dumps(result, indent=2)


class WriteScriptInput(BaseModel):
    """Input for writing a script."""
    filename: str = Field(..., description="Filename (e.g., 'exploit.py' or 'attack.sh')")
    content: str = Field(..., description="Script content")
    interpreter: str = Field(default="python3", description="Interpreter to use: python3, bash, sh")


class WriteAndRunScriptTool(BaseTool):
    """
    Write and execute a custom script in the Kali container.
    """
    name: str = "write_and_run_script"
    description: str = """
    Write a custom Python or Bash script and execute it in Kali.
    
    Use this when you need complex logic that's hard to do in a single command.
    
    Example Python script:
    filename: "exploit.py"
    content: '''
import requests
url = "http://10.1.1.20:37136/rest/products/search"
payload = "test')) UNION SELECT * FROM Products--"
r = requests.get(url, params={"q": payload})
print(r.json())
'''
    interpreter: "python3"
    
    Example Bash script:
    filename: "scan.sh"
    content: '''
#!/bin/bash
for i in {1..10}; do
    curl -s "http://10.1.1.20:37136/api/Products/$i" | jq '.data.name'
done
'''
    interpreter: "bash"
    """
    args_schema: Type[BaseModel] = WriteScriptInput
    
    def _run(self, filename: str, content: str, interpreter: str = "python3") -> str:
        soldier = get_kali_soldier()
        
        # Write the script
        write_result = soldier.write_script(filename, content)
        if not write_result.get("success", False):
            return json.dumps({"error": f"Failed to write script: {write_result}"})
        
        # Run the script
        run_result = soldier.run_script(filename, interpreter, timeout=120)
        
        # Truncate output
        max_output_size = 2500
        if run_result.get("stdout") and len(run_result["stdout"]) > max_output_size:
            original_size = len(run_result["stdout"])
            run_result["stdout"] = run_result["stdout"][:max_output_size] + f"\n... (truncated from {original_size} chars)"
        
        run_result["script"] = filename
        return json.dumps(run_result, indent=2)


# Keep simple aliases for backward compatibility but they all use kali_exec now
class SQLMapTool(BaseTool):
    """Quick sqlmap wrapper - prefer kali_exec for more control."""
    name: str = "sqlmap"
    description: str = "⚠️ DEPRECATED - Use kali_exec instead. SQLMap can hang. If you must use sqlmap, use kali_exec with timeout=60."
    args_schema: Type[BaseModel] = KaliCommandInput
    
    def _run(self, command: str = "", timeout: int = 60) -> str:
        return json.dumps({"error": "Use kali_exec instead. Example: kali_exec(command='sqlmap -u URL --batch --dbs', timeout=60)"})
