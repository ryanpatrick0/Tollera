from src.utils.logging_utils import get_logger
import time
import threading

logger = get_logger(__name__)

class ParsingResult:
    """Represents the result of a parsing operation."""
    
    def __init__(self, chunk, strategy, success=False, parsed_data=None, error=None):
        """Initialize a parsing result.
        
        Args:
            chunk: The chunk that was parsed
            strategy (str): The parsing strategy used
            success (bool): Whether parsing was successful
            parsed_data: The parsed data (if successful)
            error: Error information (if failed)
        """
        self.chunk = chunk
        self.strategy = strategy
        self.success = success
        self.parsed_data = parsed_data or {}
        self.error = error
        self.parsing_time = 0  # Time taken to parse
        self.complete = success  # Whether parsing is complete or partial

class ParsingCoordinator:
    """Coordinates the execution of parsing strategies."""
    
    def __init__(self, parsers=None):
        """Initialize the parsing coordinator.
        
        Args:
            parsers (dict, optional): Dictionary of parser implementations
        """
        # Default to empty parsers - will be provided by client code
        self.parsers = parsers or {}
        
        # Default timeout for parsing operations (seconds)
        self.default_timeout = 10
        
        # Resources limits for parsers
        self.parser_resources = {
            "GRAMMAR": {"max_concurrent": 2, "current": 0},
            "PATTERN": {"max_concurrent": 4, "current": 0},
            "EXPERT": {"max_concurrent": 2, "current": 0},
            "LLM": {"max_concurrent": 1, "current": 0}
        }
        
        logger.info(f"Initialized ParsingCoordinator with {len(self.parsers)} parsers")
    
    def invoke_parser(self, chunk, strategy, timeout=None):
        """Invoke a parser on a chunk.
        
        Args:
            chunk: Chunk to parse
            strategy (str): Parsing strategy to use
            timeout (float, optional): Timeout in seconds
            
        Returns:
            ParsingResult: Result of the parsing operation
        """
        if strategy not in self.parsers:
            logger.warning(f"Parser for strategy {strategy} not available")
            return ParsingResult(chunk, strategy, False, None, f"Parser not available: {strategy}")
        
        timeout = timeout or self.default_timeout
        start_time = time.time()
        
        # Acquire resource
        if not self._acquire_parser_resource(strategy):
            logger.warning(f"Could not acquire resource for {strategy} parser")
            return ParsingResult(chunk, strategy, False, None, "Parser resources unavailable")
        
        logger.debug(f"Invoking {strategy} parser on chunk: {chunk}")
        
        try:
            # Execute parser with timeout
            result = self._execute_with_timeout(strategy, chunk, timeout)
            elapsed = time.time() - start_time
            
            if isinstance(result, Exception):
                logger.warning(f"Parser {strategy} failed: {str(result)}")
                parsing_result = ParsingResult(chunk, strategy, False, None, str(result))
            else:
                logger.debug(f"Parser {strategy} succeeded in {elapsed:.2f}s")
                parsing_result = ParsingResult(chunk, strategy, True, result)
                
            parsing_result.parsing_time = elapsed
            return parsing_result
            
        except Exception as e:
            logger.error(f"Error invoking parser {strategy}: {str(e)}")
            return ParsingResult(chunk, strategy, False, None, str(e))
            
        finally:
            # Release resource
            self._release_parser_resource(strategy)
    
    def _execute_with_timeout(self, strategy, chunk, timeout):
        """Execute a parser with a timeout.
        
        Args:
            strategy (str): Parsing strategy
            chunk: Chunk to parse
            timeout (float): Timeout in seconds
            
        Returns:
            Result of parsing or Exception if failed
        """
        result = [None]
        error = [None]
        
        def target():
            try:
                parser = self.parsers[strategy]
                result[0] = parser.parse(chunk.text)
            except Exception as e:
                error[0] = e
        
        thread = threading.Thread(target=target)
        thread.daemon = True
        thread.start()
        thread.join(timeout)
        
        if thread.is_alive():
            # Timeout occurred
            return Exception(f"Parser timeout after {timeout}s")
        
        if error[0]:
            return error[0]
            
        return result[0]
    
    def _acquire_parser_resource(self, strategy):
        """Acquire a resource for a parser.
        
        Args:
            strategy (str): Parsing strategy
            
        Returns:
            bool: True if resource acquired, False otherwise
        """
        if strategy not in self.parser_resources:
            return True  # No resource tracking for this strategy
            
        resource = self.parser_resources[strategy]
        if resource["current"] < resource["max_concurrent"]:
            resource["current"] += 1
            return True
            
        return False
    
    def _release_parser_resource(self, strategy):
        """Release a resource for a parser.
        
        Args:
            strategy (str): Parsing strategy
        """
        if strategy in self.parser_resources:
            resource = self.parser_resources[strategy]
            if resource["current"] > 0:
                resource["current"] -= 1
    
    def aggregate_parsing_results(self, results):
        """Aggregate results from multiple parsers.
        
        Args:
            results (list): List of ParsingResult objects
            
        Returns:
            ParsingResult: Aggregated result
        """
        if not results:
            return None
            
        # Start with the first result as base
        base_result = results[0]
        
        # If we have a successful result, use it
        for result in results:
            if result.success:
                return result
                
        # If no successful results, combine error information
        errors = [f"{r.strategy}: {r.error}" for r in results if r.error]
        error_message = "; ".join(errors) if errors else "All parsers failed"
        
        return ParsingResult(
            base_result.chunk,
            "AGGREGATE",
            False,
            None,
            error_message
        )
    
    def normalize_parser_output(self, result, strategy):
        """Normalize parser output to a consistent format.
        
        Args:
            result (ParsingResult): Parsing result to normalize
            strategy (str): Strategy that produced the result
            
        Returns:
            dict: Normalized output
        """
        if not result or not result.success:
            return {}
            
        # For now, just return the parsed data as is
        # In a real implementation, this would convert to a standard format
        return result.parsed_data