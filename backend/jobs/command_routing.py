"""Fixed command lanes; the legacy diagnostic topic and group stay compatible."""

LEGACY_COMMANDS = "system.commands"
MARKET_COMMANDS = "market-data.commands"
ANALYSIS_COMMANDS = "analysis.commands"
PYTHON_COMMANDS = "analysis.python.commands"
COMMAND_TOPICS = frozenset({LEGACY_COMMANDS, MARKET_COMMANDS, ANALYSIS_COMMANDS, PYTHON_COMMANDS})

LANE_TOPICS = {
    "legacy": (LEGACY_COMMANDS,),
    "market-data": (MARKET_COMMANDS,),
    # Python and AI each get an ordered consumer; admission in one cannot stall the other.
    "analysis": (PYTHON_COMMANDS, ANALYSIS_COMMANDS),
}
COMMAND_GROUPS = {
    LEGACY_COMMANDS: "traiding.system.diagnostics.v1",
    MARKET_COMMANDS: "traiding.market-data.commands.v1",
    ANALYSIS_COMMANDS: "traiding.analysis.commands.v1",
    PYTHON_COMMANDS: "traiding.analysis.python.commands.v1",
}

_JOB_COMMANDS = {
    "SYSTEM_DIAGNOSTIC": ("RunSystemDiagnostic", "system", LEGACY_COMMANDS),
    "MARKET_IMPORT": ("ImportMarketData", "market-data", MARKET_COMMANDS),
    "SOURCE_TEST": ("TestMarketDataSource", "market-data", MARKET_COMMANDS),
    "TECHNICAL_ANALYSIS": ("RunTechnicalAnalysis", "analysis", PYTHON_COMMANDS),
    "AI_ANALYSIS": ("RunAIAnalysis", "analysis", ANALYSIS_COMMANDS),
    "FULL_ANALYSIS": ("RunFullAnalysis", "analysis", ANALYSIS_COMMANDS),
}


def job_command_route(job_type: str, *, split: bool) -> tuple[str, str, str]:
    message_type, source, topic = _JOB_COMMANDS[job_type]
    return message_type, source, topic if split else LEGACY_COMMANDS
