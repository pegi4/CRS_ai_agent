"""
CTF Solver Crew - Simplified Architecture
Main crew orchestration for the autonomous OWASP Juice Shop CTF solver.
"""
import logging
import os

# Suppress LiteLLM proxy errors (known issue: tries to import proxy deps even when not using proxy)
os.environ.setdefault("LITELLM_LOG", "ERROR")
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
logging.getLogger("litellm").setLevel(logging.CRITICAL)
logging.getLogger("LiteLLM.proxy").setLevel(logging.CRITICAL)
logging.getLogger("litellm.proxy").setLevel(logging.CRITICAL)

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List

# Import simplified tools
from .tools.juice_shop_client import (
    JuiceShopHTTPTool,
    JuiceShopLoginTool,
    VerifyChallengeSolvedTool,
    GetCaptchaTool,
    GetStatusTool,
)
from .tools.kali_soldier import (
    KaliExecTool,
    WriteAndRunScriptTool,
)
from .tools.knowledge_base_tools import (
    LoadChallengeKnowledgeTool,
    ListChallengesByDifficultyTool,
    GetSolvableChallengesTool,
)


@CrewBase
class CTFSolverCrew:
    """CTF Solver Crew - Autonomous OWASP Juice Shop exploit team"""
    
    agents: List[BaseAgent]
    tasks: List[Task]
    
    @agent
    def coordinator(self) -> Agent:
        """Coordinator agent - manages challenge selection and progress."""
        return Agent(
            config=self.agents_config['coordinator'],
            verbose=True,
            tools=[
                ListChallengesByDifficultyTool(),
                GetSolvableChallengesTool(),
                GetStatusTool(),
            ]
        )
    
    @agent
    def exploit_agent(self) -> Agent:
        """Exploit agent - executes exploits against Juice Shop."""
        return Agent(
            config=self.agents_config['exploit_agent'],
            verbose=True,
            memory=True,  # Enable memory to store learnings and reduce context bloat
            respect_context_window=True,  # Auto-summarize when context exceeds limits (default)
            tools=[
                # Knowledge
                LoadChallengeKnowledgeTool(),
                
                # Juice Shop Client (session-persistent)
                JuiceShopHTTPTool(),
                JuiceShopLoginTool(),
                GetCaptchaTool(),
                
                # Verification
                VerifyChallengeSolvedTool(),
                
                # Kali Soldier (FULL ACCESS to Kali Linux)
                KaliExecTool(),           # Run ANY command
                WriteAndRunScriptTool(),  # Write & execute custom scripts
            ]
        )
    
    @task
    def select_challenge_task(self) -> Task:
        """Task to select the next challenge to attempt."""
        return Task(
            config=self.tasks_config['select_challenge_task']
        )
    
    @task
    def solve_challenge_task(self) -> Task:
        """Task to solve the selected challenge."""
        return Task(
            config=self.tasks_config['solve_challenge_task'],
            context=[self.select_challenge_task()]
        )
    
    @crew
    def crew(self) -> Crew:
        """Creates the CTF Solver crew."""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
            tracing=True
        )
