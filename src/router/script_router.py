from src.utils.logging_utils import get_logger
from src.chunk_extractor import ChunkExtractor
from src.pattern_classifier import PatternClassifier, PatternRegistry
from src.context_tracker import ContextTracker
from src.strategy_selector import StrategySelector
from src.parsing_coordinator import ParsingCoordinator, ParsingResult

logger = get_logger(__name__)

class ScriptRouter:
    """Main orchestration class for the Qlik script pattern recognition router."""
    
    def __init__(self, parsers=None):
        """Initialize the script router.
        
        Args:
            parsers (dict, optional): Dictionary of parser implementations
        """
        self.chunk_extractor = ChunkExtractor()
        # Initialize pattern classifier without passing a registry directly
        self.pattern_classifier = PatternClassifier()
        # Create the registry separately if needed for other operations
        self.pattern_registry = self.pattern_classifier.registry
        self.context_tracker = ContextTracker()
        self.strategy_selector = StrategySelector()
        self.parsing_coordinator = ParsingCoordinator(parsers)
        
        logger.info("Initialized ScriptRouter")
    
    def route_script(self, script_text):
        """Process a Qlik script and route chunks to appropriate parsers.
        
        Args:
            script_text (str): The Qlik script text
            
        Returns:
            dict: Results of the routing and parsing operation
        """
        logger.info("Starting script routing process")
        
        # Extract chunks from the script
        chunks = self.chunk_extractor.extract_chunks(script_text)
        logger.info(f"Extracted {len(chunks)} chunks from script")
        
        # Classify each chunk
        for chunk in chunks:
            self.pattern_classifier.classify_chunk(chunk)
            
        # Update context with all chunks
        for chunk in chunks:
            self.context_tracker.update_context(chunk)
            
        # Select strategy and parse each chunk
        results = []
        for chunk in chunks:
            result = self._process_chunk(chunk)
            results.append(result)
            
        # Prepare final output
        return self._prepare_output(chunks, results)
    
    def route_scripts_batch(self, script_list):
        """Process multiple Qlik scripts efficiently.
        
        Args:
            script_list (list): List of script texts
            
        Returns:
            list: List of routing results
        """
        return [self.route_script(script) for script in script_list]
    
    def _process_chunk(self, chunk):
        """Process a single chunk.
        
        Args:
            chunk: Chunk to process
            
        Returns:
            dict: Result of processing
        """
        # Select parsing strategy
        primary_strategy, fallback_strategies = self.strategy_selector.select_strategy(
            chunk, self.pattern_classifier)
        
        # Check if parallel parsing is beneficial
        parallel_strategies = self.strategy_selector.select_parallel_strategies(chunk)
        
        if parallel_strategies:
            # Execute multiple strategies in parallel
            results = []
            for strategy in parallel_strategies:
                result = self.parsing_coordinator.invoke_parser(chunk, strategy)
                results.append(result)
                
            # Aggregate results
            result = self.parsing_coordinator.aggregate_parsing_results(results)
            
            # Update performance metrics
            for r in results:
                self.strategy_selector.update_performance(r.strategy, r.success)
                
            return result
        else:
            # Try primary strategy first
            result = self.parsing_coordinator.invoke_parser(chunk, primary_strategy)
            self.strategy_selector.update_performance(primary_strategy, result.success)
            
            # If primary strategy failed, try fallbacks
            if not result.success and fallback_strategies:
                return self._handle_fallbacks(chunk, fallback_strategies)
                
            return result
    
    def _handle_fallbacks(self, chunk, fallback_strategies):
        """Handle fallback parsing when primary strategy fails.
        
        Args:
            chunk: Chunk to parse
            fallback_strategies (list): List of fallback strategies
            
        Returns:
            ParsingResult: Result from successful strategy or last attempted
        """
        logger.debug(f"Trying fallback strategies for chunk: {chunk}")
        
        for strategy in fallback_strategies:
            result = self.parsing_coordinator.invoke_parser(chunk, strategy)
            self.strategy_selector.update_performance(strategy, result.success)
            
            if result.success:
                logger.debug(f"Fallback strategy {strategy} succeeded")
                return result
                
        # If all fallbacks failed, return the last result
        return result
    
    def _prepare_output(self, chunks, results):
        """Prepare final output from parsing results.
        
        Args:
            chunks (list): List of chunks
            results (list): List of parsing results
            
        Returns:
            dict: Structured output
        """
        output = {
            "success": all(r.success for r in results if r),
            "chunks": [],
            "context": self.context_tracker.context.to_dict()
        }
        
        for i, chunk in enumerate(chunks):
            result = results[i] if i < len(results) else None
            
            chunk_output = {
                "id": id(chunk),
                "text": chunk.text,
                "lines": (chunk.start_line, chunk.end_line),
                "type": chunk.chunk_type,
                "confidence": chunk.pattern_confidence if hasattr(chunk, "pattern_confidence") else 0,
                "parsing": {
                    "success": result.success if result else False,
                    "strategy": result.strategy if result else "NONE",
                    "error": result.error if result and not result.success else None,
                    "time": result.parsing_time if result else 0
                }
            }
            
            # Include parsed data if successful
            if result and result.success and result.parsed_data:
                chunk_output["parsed"] = result.parsed_data
                
            # Include dependencies
            chunk_output["dependencies"] = self.context_tracker.get_dependencies(chunk)
                
            output["chunks"].append(chunk_output)
            
        return output
    
    def recover_from_errors(self, chunk, error):
        """Handle and recover from parsing errors.
        
        Args:
            chunk: Chunk with error
            error: Error information
            
        Returns:
            ParsingResult: Partial result or error result
        """
        logger.warning(f"Attempting to recover from error in chunk {chunk}: {error}")
        
        # For now, just return an error result
        # In a real implementation, this would try recovery techniques
        return ParsingResult(
            chunk,
            "ERROR_RECOVERY",
            False,
            None,
            f"Unrecoverable error: {error}"
        )