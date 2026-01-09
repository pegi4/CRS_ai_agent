# CTF Solver Tools - Simplified Architecture

# Core Juice Shop Client (session-persistent)
from .juice_shop_client import (
    JuiceShopHTTPTool,
    JuiceShopLoginTool,
    VerifyChallengeSolvedTool,
    GetCaptchaTool,
    GetStatusTool,
    get_juice_shop_client,
)

# Kali Soldier (Docker-based security tools - FULL ACCESS)
from .kali_soldier import (
    KaliExecTool,
    WriteAndRunScriptTool,
    get_kali_soldier,
)

# Knowledge Base
from .knowledge_base_tools import (
    LoadChallengeKnowledgeTool,
    ListChallengesByDifficultyTool,
    GetSolvableChallengesTool,
    get_live_solve_status,
    UNSOLVABLE_CHALLENGES,
    PRIORITY_CHALLENGES,
)

# CTFd (flag submission)
from .ctfd_tools import (
    CTFdSubmitFlagTool,
    CTFdGetChallengesTool,
)

__all__ = [
    # Juice Shop
    'JuiceShopHTTPTool',
    'JuiceShopLoginTool',
    'VerifyChallengeSolvedTool',
    'GetCaptchaTool',
    'GetStatusTool',
    'get_juice_shop_client',
    
    # Kali Soldier (FULL ACCESS)
    'KaliExecTool',
    'WriteAndRunScriptTool',
    'get_kali_soldier',
    
    # Knowledge Base
    'LoadChallengeKnowledgeTool',
    'ListChallengesByDifficultyTool',
    'GetSolvableChallengesTool',
    'get_live_solve_status',
    'UNSOLVABLE_CHALLENGES',
    'PRIORITY_CHALLENGES',
    
    # CTFd
    'CTFdSubmitFlagTool',
    'CTFdGetChallengesTool',
]
