from src.utils.logging_utils import get_logger

logger = get_logger(__name__)

class StrategySelector:
    """Selects appropriate parsing strategies for chunks."""
    
    def __init__(self, available_strategies=None):
        """Initialize the strategy selector.
        
        Args:
            available_strategies (dict, optional): Available parsing strategies
        """
        # Default strategies
        self.available_strategies = available_strategies or {
            "GRAMMAR": {"priority": 1, "description": "Grammar-based (ANTLR) parsing"},
            "PATTERN": {"priority": 2, "description": "Pattern matching parsing"},
            "EXPERT": {"priority": 3, "description": "Expert system parsing"},
            "LLM": {"priority": 4, "description": "LLM-enhanced parsing"}
        }
        
        # Define the default fallback chain (lowest priority first)
        self.default_fallback_chain = ["LLM", "EXPERT", "PATTERN", "GRAMMAR"]
        
        # Enhanced strategy mapping configuration - matches pattern types from YAML
        # Updated to include ALL pattern types from function_patterns.yaml
        self.strategy_map = {
            # Original map entries (for backward compatibility)
            "LOAD": ["GRAMMAR", "EXPERT", "LLM"],
            "VARIABLE": ["PATTERN", "GRAMMAR"],
            "IF": ["GRAMMAR", "EXPERT", "LLM"],
            "INCLUDE": ["PATTERN"],
            "STORE": ["PATTERN", "EXPERT", "LLM"],
            "SET_ANALYSIS": ["EXPERT", "LLM"],
            "UNKNOWN": ["LLM", "EXPERT"],
            
            # New entries from patterns YAML file
            "SET": ["PATTERN", "EXPERT", "LLM"],
            "LET": ["PATTERN", "EXPERT", "LLM"],
            "TRACE": ["PATTERN", "EXPERT", "LLM"],
            "SECTION": ["PATTERN", "EXPERT"],
            "LOAD_RESIDENT": ["PATTERN", "EXPERT", "LLM"],
            "LOAD_INLINE": ["EXPERT", "PATTERN", "LLM"],
            "MAPPING_LOAD": ["PATTERN", "EXPERT", "LLM"],
            "LOAD_CROSSTABLE": ["EXPERT", "PATTERN", "LLM"],
            "LOAD_GENERIC": ["EXPERT", "PATTERN", "LLM"],
            "SELECT": ["GRAMMAR", "EXPERT", "LLM"],
            "JOIN": ["PATTERN", "EXPERT", "LLM"],
            "CONCATENATE": ["PATTERN", "EXPERT"],
            "KEEP": ["PATTERN", "EXPERT"],
            "DROP_TABLE": ["PATTERN", "EXPERT"],
            "DROP_FIELD": ["PATTERN", "EXPERT"],
            "RENAME_TABLE": ["PATTERN", "EXPERT"],
            "RENAME_FIELD": ["PATTERN", "EXPERT"],
            "QUALIFY": ["PATTERN", "EXPERT"],
            "UNQUALIFY": ["PATTERN", "EXPERT"],
            "IF_BLOCK": ["EXPERT", "PATTERN", "LLM"],
            "ELSEIF": ["PATTERN", "EXPERT"],
            "ELSE": ["PATTERN", "EXPERT"],
            "END_IF": ["PATTERN", "EXPERT"],
            "SWITCH": ["EXPERT", "PATTERN", "LLM"],
            "CASE": ["PATTERN", "EXPERT"],
            "OTHERWISE": ["PATTERN", "EXPERT"],
            "END_SWITCH": ["PATTERN", "EXPERT"],
            "FOR_TO": ["EXPERT", "PATTERN", "LLM"],
            "FOR_EACH": ["EXPERT", "PATTERN", "LLM"],
            "NEXT": ["PATTERN", "EXPERT"],
            "DO_WHILE": ["EXPERT", "PATTERN", "LLM"],
            "LOOP": ["PATTERN", "EXPERT"],
            "EXIT_SCRIPT": ["PATTERN", "EXPERT"],
            "EXIT_LOOP": ["PATTERN", "EXPERT"],
            "FUNCTION_DECLARE": ["EXPERT", "PATTERN", "LLM"],
            "FUNCTION_RETURN": ["PATTERN", "EXPERT"],
            "END_FUNCTION": ["PATTERN", "EXPERT"],
            "SUB_DECLARE": ["EXPERT", "PATTERN", "LLM"],
            "END_SUB": ["PATTERN", "EXPERT"],
            "CALL": ["PATTERN", "EXPERT", "LLM"],
            "FUNC_APPLYMAP": ["PATTERN", "EXPERT"],
            "FUNC_SUBFIELD": ["PATTERN", "EXPERT"],
            "CONNECT": ["EXPERT", "PATTERN", "LLM"],
            "DISCONNECT": ["PATTERN", "EXPERT"],
            "NOCONCATENATE": ["PATTERN", "EXPERT"],
            "MAP_USING": ["EXPERT", "PATTERN"],
            "UNMAP": ["PATTERN", "EXPERT"],
            "TAG": ["PATTERN", "EXPERT"],
            "UNTAG": ["PATTERN", "EXPERT"]
        }
        
        # Confidence thresholds for strategies
        self.confidence_thresholds = {
            "GRAMMAR": 0.6,
            "PATTERN": 0.7,
            "EXPERT": 0.5,
            "LLM": 0.3  # Lower threshold for fallback strategy
        }
        
        # Performance tracking
        self.strategy_performance = {
            strategy: {"success": 0, "failure": 0} 
            for strategy in self.available_strategies
        }
        
        logger.info(f"Initialized StrategySelector with {len(self.available_strategies)} strategies")
        
# --------------Temp comment out select_strategy method to force LLM selection. This should be restored later-----------------------------------------------------------------------------------------------------------------------------------------------
#    def select_strategy(self, chunk, classifier=None):
#        """Select the appropriate parsing strategy for a chunk.
 #       
  #      Args:
#            chunk: Chunk to select strategy for
#            classifier (PatternClassifier, optional): Classifier to get preferred strategy
#            
#        Returns:
#            tuple: (primary_strategy, fallback_strategies)
#        """
#        # Get preferred strategy from classifier if available
#        preferred_strategy = None
#        if classifier:
#            preferred_strategy = classifier.get_preferred_strategy(chunk)
#            logger.debug(f"Preferred strategy from classifier for chunk: {preferred_strategy}")
#            
#        # Determine chunk type
##        chunk_type = chunk.chunk_type or "UNKNOWN"
#        logger.debug(f"Selecting strategy for chunk type: {chunk_type}, text: '{chunk.text[:50]}...'")
#        
#        # Get candidate strategies for this chunk type
 #       candidate_strategies = self.strategy_map.get(chunk_type, ["LLM", "EXPERT"])
 #       logger.debug(f"Initial candidate strategies for {chunk_type}: {candidate_strategies}")
#        
#        # If we have a preferred strategy, prioritize it
#        if preferred_strategy and preferred_strategy in self.available_strategies:
#            # Don't prioritize if it's already the first strategy
#            if not candidate_strategies or candidate_strategies[0] != preferred_strategy:
#                # Remove if already in the list
#                if preferred_strategy in candidate_strategies:
#                    candidate_strategies.remove(preferred_strategy)
#                # Insert at beginning
#                candidate_strategies.insert(0, preferred_strategy)
#                logger.debug(f"Prioritized preferred strategy: {preferred_strategy}")
#        
#        # Check pattern confidence against thresholds
#        if hasattr(chunk, 'pattern_confidence') and chunk.pattern_confidence > 0:
#            filtered_strategies = []
#            confidence = chunk.pattern_confidence
#            for strategy in candidate_strategies:
#                if confidence >= self.confidence_thresholds.get(strategy, 0):
#                    filtered_strategies.append(strategy)
#            
#            if filtered_strategies:
#                logger.debug(f"Filtered strategies by confidence {confidence}: {filtered_strategies}")
#                candidate_strategies = filtered_strategies
#        
#        # Adjust based on past performance
#        original_candidates = list(candidate_strategies)  # Save for logging
#        candidate_strategies = self._adjust_strategies_by_performance(candidate_strategies)
#        if original_candidates != candidate_strategies:
#            logger.debug(f"Reordered by performance: {original_candidates} -> {candidate_strategies}")
        
        # Ensure we have at least one strategy
#        if not candidate_strategies:
#            candidate_strategies = ["LLM"]  # Default fallback
#        
#        primary_strategy = candidate_strategies[0]
#        fallback_strategies = candidate_strategies[1:] if len(candidate_strategies) > 1 else []
#        
#        logger.debug(f"Final selection: primary={primary_strategy}, fallbacks={fallback_strategies}")
#        return primary_strategy, fallback_strategies
 #-----------------------------------------------------------------------------------------------------------------------------------------------

# Remove when done testing and restore above version
    def select_strategy(self, chunk, classifier=None):
        """
        Select the appropriate parsing strategy for a chunk.
        *** MODIFIED FOR TESTING: Always returns 'LLM' ***

        Args:
            chunk: Chunk to select strategy for
            classifier (PatternClassifier, optional): Classifier (ignored in this version)

        Returns:
            tuple: (primary_strategy, fallback_strategies) -> Always ("LLM", []) for testing
        """
        primary_strategy = "LLM"
        # You could define a fixed fallback chain here if desired, e.g.,
        # fallback_strategies = ["EXPERT", "PATTERN", "GRAMMAR"]
        fallback_strategies = [] # Forcing only LLM for this test

        logger.warning(f"*** FORCING LLM STRATEGY FOR TESTING on chunk type: {chunk.chunk_type} ***")
        logger.debug(f"Forced selection: primary={primary_strategy}, fallbacks={fallback_strategies}")
        return primary_strategy, fallback_strategies
 
    def _adjust_strategies_by_performance(self, strategies):
        """Adjust strategy order based on past performance.
        
        Args:
            strategies (list): List of strategy names
            
        Returns:
            list: Reordered list of strategies
        """
        # Early return if there's nothing to adjust
        if not strategies or len(strategies) <= 1:
            return strategies
            
        # Calculate success rate for each strategy
        success_rates = {}
        for strategy in strategies:
            perf = self.strategy_performance.get(strategy, {"success": 0, "failure": 0})
            total = perf["success"] + perf["failure"]
            if total > 0:
                success_rates[strategy] = perf["success"] / total
            else:
                # Default to the original priority if no data
                success_rates[strategy] = 1.0 / self.available_strategies.get(strategy, {}).get("priority", 999)
        
        # Sort strategies by success rate (highest first)
        return sorted(strategies, key=lambda s: success_rates.get(s, 0), reverse=True)
    
    def update_performance(self, strategy, success):
        """Update performance tracking for a strategy.
        
        Args:
            strategy (str): Strategy name
            success (bool): Whether the strategy was successful
        """
        if strategy not in self.strategy_performance:
            logger.debug(f"Initializing performance tracking for new strategy: {strategy}")
            self.strategy_performance[strategy] = {"success": 0, "failure": 0}
            
        if success:
            self.strategy_performance[strategy]["success"] += 1
        else:
            self.strategy_performance[strategy]["failure"] += 1
        
        logger.debug(f"Updated performance for {strategy}: {self.strategy_performance[strategy]}")
    
    def select_parallel_strategies(self, chunk):
        """Determine if parallel parsing is beneficial and select strategies.
        
        Args:
            chunk: Chunk to parse
            
        Returns:
            list: List of strategies to run in parallel, or empty list if not needed
        """
        # For complex or ambiguous patterns, try multiple strategies
        if hasattr(chunk, 'pattern_confidence') and chunk.pattern_confidence < 0.5:
            # If confidence is low, try parallel strategies
            if chunk.chunk_type in ["SET_ANALYSIS", "UNKNOWN"]:
                return ["EXPERT", "LLM"]
        
        # By default, don't use parallel parsing
        return []
    
    def determine_fallback_chain(self, primary_strategy):
        """Determine the fallback chain for a primary strategy.
        
        Args:
            primary_strategy (str): The primary strategy
            
        Returns:
            list: Ordered list of fallback strategies
        """
        all_strategies = list(self.available_strategies.keys())
        
        # Remove the primary strategy
        if primary_strategy in all_strategies:
            all_strategies.remove(primary_strategy)
            
        # Sort remaining strategies by priority
        return sorted(all_strategies, 
                      key=lambda s: self.available_strategies.get(s, {}).get("priority", 999))
                      
    def reset_performance(self):
        """Reset all performance statistics.
        Useful for testing or when you want to start fresh.
        """
        for strategy in self.strategy_performance:
            self.strategy_performance[strategy] = {"success": 0, "failure": 0}
        logger.info("Reset all strategy performance statistics")