import time
import logging
import mysql.connector
from mysql.connector import pooling
from app.utils.logger import logger
from app.utils.errors import DatabaseError

# Global reference to the connection pool
_db_pool = None
_pool_error_msg = None

def init_db_pool(config_class):
    """Initialize the MySQL Connection Pool.
    If initialization fails, logs a clear warning/error and saves the error message.
    This prevents the application from crashing on boot and allows graceful degradation.
    """
    global _db_pool, _pool_error_msg
    _db_pool = None
    _pool_error_msg = None

    try:
        # Validate that configurations are present
        config_class.validate()
    except Exception as e:
        _pool_error_msg = f"Configuration Validation Failed: {str(e)}"
        logger.critical(_pool_error_msg)
        return False

    db_config = {
        "host": config_class.DB_HOST,
        "port": int(config_class.DB_PORT),
        "user": config_class.DB_USER,
        "password": config_class.DB_PASSWORD,
        "database": config_class.DB_NAME,
        "pool_name": config_class.DB_POOL_NAME,
        "pool_size": config_class.DB_POOL_SIZE,
        "autocommit": False  # Enforce manual transaction management
    }

    # Capped retries for initial pool connection
    max_retries = 3
    retry_delay = 2
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Attempting to initialize MySQL Connection Pool (Attempt {attempt}/{max_retries})...")
            # Create connection pool
            _db_pool = pooling.MySQLConnectionPool(**db_config)
            
            # Validate pool works by testing a connection ping
            conn = _db_pool.get_connection()
            conn.ping(reconnect=True)
            conn.close()

            logger.info("MySQL Connection Pool successfully initialized.")
            _pool_error_msg = None
            return True
        except mysql.connector.Error as err:
            logger.warning(f"Connection attempt {attempt} failed: {err.msg if hasattr(err, 'msg') else str(err)}")
            if attempt < max_retries:
                time.sleep(retry_delay)
            else:
                _pool_error_msg = (
                    "Could not establish connection to the MySQL database. "
                    f"Details: {err.msg if hasattr(err, 'msg') else str(err)}. "
                    "Ensure MySQL RDS is running, accessible, and credentials are correct."
                )
                logger.error(_pool_error_msg)
        except Exception as e:
            _pool_error_msg = f"Unexpected database connection setup error: {str(e)}"
            logger.critical(_pool_error_msg)
            break

    return False

def get_connection():
    """Retrieve a connection from the pool.
    Performs ping validation and retry logic.
    Raises DatabaseError if pool is uninitialized or connection fails.
    """
    global _db_pool, _pool_error_msg
    if _db_pool is None:
        error_msg = _pool_error_msg or "Database Connection Pool is not initialized."
        raise DatabaseError(f"Database Unavailable: {error_msg}")

    max_retries = 3
    retry_delay = 1
    for attempt in range(1, max_retries + 1):
        try:
            conn = _db_pool.get_connection()
            # Validate connection health
            conn.ping(reconnect=True, attempts=3, delay=1)
            return conn
        except mysql.connector.Error as err:
            logger.warning(f"DB RECONNECT ATTEMPT: Failed to fetch healthy pooled connection (Attempt {attempt}/{max_retries}): {str(err)}")
            if attempt < max_retries:
                time.sleep(retry_delay)
            else:
                raise DatabaseError(f"Database Connection Timeout/Failure: {str(err)}")
        except Exception as e:
            raise DatabaseError(f"Unexpected connection retrieval error: {str(e)}")

def profile_query(query, duration_ms):
    """Analyze and log query execution profiling metrics without raw SQL query leakage."""
    try:
        query_upper = query.strip().upper()
        words = query_upper.split()
        q_type = words[0] if words else "UNKNOWN"
        
        table_target = "UNKNOWN"
        for table in ['CUSTOMERS', 'PURCHASES', 'TICKETS']:
            if table in query_upper:
                table_target = table.lower()
                break
                
        log_msg = f"DB QUERY PROFILE | Type: {q_type} | Table: {table_target} | Duration: {duration_ms}ms"
        
        if duration_ms > 500:
            logger.warning(f"{log_msg} | WARNING: Slow database query execution detected.")
        else:
            logger.info(log_msg)
    except Exception as e:
        logger.error(f"Error profiling query metrics: {str(e)}")

class TransactionContext:
    """Context manager for safe, transaction-bound DB operations.
    Handles cursor lifecycle, automatic commits, rollbacks, and connection recycling.
    """
    def __init__(self):
        self.conn = None
        self.cursor = None

    def __enter__(self):
        try:
            self.conn = get_connection()
            # Explicitly start transaction
            self.conn.start_transaction()
            # Return dictionary cursor for cleaner key-value database retrieval
            self.cursor = self.conn.cursor(dictionary=True)
            return self.cursor
        except Exception as e:
            self.cleanup()
            raise e

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            # An error occurred inside the block, execute rollback
            if self.conn:
                try:
                    logger.warning(f"Transaction failed. Rolling back database changes. Exception: {exc_val}")
                    self.conn.rollback()
                except Exception as rollback_err:
                    logger.critical(f"FATAL: Database rollback failed: {str(rollback_err)}")
        else:
            # Success, commit changes
            if self.conn:
                try:
                    self.conn.commit()
                except Exception as commit_err:
                    logger.error(f"Transaction commit failed: {str(commit_err)}")
                    try:
                        self.conn.rollback()
                    except Exception:
                        pass
                    raise DatabaseError(f"Failed to commit transaction: {str(commit_err)}")
        
        self.cleanup()
        return False  # Do not suppress exceptions; bubble them up to the service/error handler

    def cleanup(self):
        """Ensure both cursor and connection are closed and returned to the pool safely."""
        if self.cursor:
            try:
                self.cursor.close()
            except Exception as e:
                logger.debug(f"Cursor close error: {str(e)}")
            self.cursor = None
            
        if self.conn:
            try:
                self.conn.close()  # Returns connection back to the MySQL Connection Pool
            except Exception as e:
                logger.debug(f"Connection close/release error: {str(e)}")
            self.conn = None

def execute_query(query, params=None, fetch=None):
    """Execute a parameterized query with production execution timing."""
    if params is None:
        params = ()

    start_time = time.time()
    # Execute inside standard TransactionContext
    with TransactionContext() as cursor:
        try:
            cursor.execute(query, params)
            
            # Profile and log execution time securely
            duration_ms = int((time.time() - start_time) * 1000)
            profile_query(query, duration_ms)
            
            if fetch == 'all':
                return cursor.fetchall()
            elif fetch == 'one':
                return cursor.fetchone()
            else:
                # Return insert ID or modified row count for write operations
                if cursor.lastrowid:
                    return cursor.lastrowid
                return cursor.rowcount
        except mysql.connector.Error as err:
            duration_ms = int((time.time() - start_time) * 1000)
            logger.error(f"DB QUERY FAILURE | Duration: {duration_ms}ms | Error: {str(err)}")
            raise DatabaseError(f"Database operation failed: {err.msg if hasattr(err, 'msg') else str(err)}")

def check_db_health():
    """Verify if the database pool is active and accepting queries.
    Returns:
        (bool, str): Status flag and status description.
    """
    global _db_pool, _pool_error_msg
    if _db_pool is None:
        return False, _pool_error_msg or "Database Connection Pool is not initialized."
    
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
        return True, "Database Connection is Healthy."
    except Exception as e:
        logger.error(f"DB Health check failed: {str(e)}")
        return False, f"DB Health check failed: {str(e)}"

def run_migrations():
    """Runs database migrations once during startup to keep the schema up-to-date.
    
    Verifies column existence using INFORMATION_SCHEMA and executes alteration blocks
    safely with rollback capability.
    """
    logger.info("Starting schema verification and self-healing migrations...")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        # Explicit transaction lifecycle for migration commands
        conn.start_transaction()
        cursor = conn.cursor(dictionary=True)
        
        # 1. Check if 'category' column exists in 'tickets' table using INFORMATION_SCHEMA
        check_query = """
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
              AND TABLE_NAME = 'tickets' 
              AND COLUMN_NAME = 'category'
        """
        cursor.execute(check_query)
        result = cursor.fetchone()
        
        if not result:
            logger.info("Migration status: 'category' column is missing in 'tickets' table. Executing schema upgrade...")
            
            # Execute ALTER TABLE
            alter_query = "ALTER TABLE tickets ADD COLUMN category VARCHAR(100) NOT NULL DEFAULT 'Technical Support'"
            cursor.execute(alter_query)
            logger.info("Migration status: Column 'category' added to 'tickets' table.")
            
            # Add an index on the category column since we will filter and search it frequently
            # First, check if index already exists to prevent duplicate index exceptions
            cursor.execute("""
                SELECT INDEX_NAME 
                FROM INFORMATION_SCHEMA.STATISTICS 
                WHERE TABLE_SCHEMA = DATABASE() 
                  AND TABLE_NAME = 'tickets' 
                  AND INDEX_NAME = 'idx_tickets_category'
            """)
            index_exists = cursor.fetchone()
            if not index_exists:
                cursor.execute("CREATE INDEX idx_tickets_category ON tickets (category)")
                logger.info("Migration status: Index idx_tickets_category created successfully on tickets(category).")
            
            conn.commit()
            logger.info("Migration completed successfully: 'tickets' table has been upgraded with 'category' column.")
        else:
            logger.info("Migration status: Schema is up-to-date. Column 'category' already exists in 'tickets' table.")
            
    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        logger.critical(f"Database Migration Failed! Rolling back changes. Error: {str(e)}\n{tb_str}")
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.critical(f"Rollback during migration failed: {str(rollback_err)}")
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass
        if conn:
            try:
                conn.close() # Return connection back to the MySQL Connection Pool safely
            except Exception:
                pass
