import os
from typing import Optional
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine
from langchain_core.tools import tool
from dotenv import load_dotenv

# Load environment variables (e.g., MYSQL_URL, POSTGRES_URL)
load_dotenv()

ENGINES = {"mysql": None, "postgres": None}

def _get_db_engine(db_type: str) -> Engine:
    """Helper method to get the SQLAlchemy engine based on db_type with connection pooling."""
    db_type = db_type.lower()
    mapping_key = "postgres" if db_type in ("postgres", "postgresql") else "mysql"
    
    if ENGINES.get(mapping_key):
        return ENGINES[mapping_key]
        
    if mapping_key == "postgres":
        url = os.getenv("POSTGRES_URL")
    else:
        url = os.getenv("MYSQL_URL")
        
    if not url:
        raise ValueError(f"Connection URL for {db_type} is not set in environment variables.")
        
    ENGINES[mapping_key] = create_engine(url, pool_pre_ping=True, pool_recycle=3600)
    return ENGINES[mapping_key]

def set_database_context(conn, db_type: str, database_name: str):
    """Sets the database context or schema for the given connection."""
    db_type = db_type.lower()
    if db_type in ("postgres", "postgresql"):
        # For Postgres, map database_name to the schema search path
        conn.execute(text(f'SET search_path TO "{database_name}";'))
    else:
        # For MySQL, use the database
        conn.execute(text(f"USE `{database_name}`;"))

@tool
def connect_to_database(db_type: str = "mysql") -> str:
    """
    Validates that a connection can be established with the target database engine 
    using the corresponding environment variable URL.
    
    Args:
        db_type (str, optional): The type of database engine to connect to. 
                                 Accepts "mysql" or "postgresql". Defaults to "mysql".
                                 
    Returns:
        str: A confirmation string on success, or an explicit error message on failure.
    """
    try:
        engine = _get_db_engine(db_type)
        with engine.connect() as conn:
            # A simple connection assertion
            pass 
        return f"Successfully connected to {db_type} database."
    except Exception as e:
        return f"Error connecting to {db_type} database: {str(e)}"

@tool
def check_database_health(db_type: str = "mysql") -> str:
    """
    Executes a lightweight canary query (SELECT 1;) to ensure the target database cluster 
    is active and responsive.
    
    Args:
        db_type (str, optional): The database engine to connect to. Defaults to "mysql".
        
    Returns:
        str: A health status string on success, or the detailed failure exception.
    """
    try:
        engine = _get_db_engine(db_type)
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1;")).fetchone()
            if result and (result[0] == 1 or result[0] == '1'):
                return f"Database {db_type} is healthy and responsive."
            else:
                return f"Database {db_type} health check failed, returned unexpected result: {result}"
    except Exception as e:
        return f"Error executing health check on {db_type} database: {str(e)}"

@tool
def fetch_database_schema(database_name: str, table_name: Optional[str] = None, db_type: str = "mysql") -> str:
    """
    Fetches the schema of the database. If table_name is provided, returns the schema of that specific table.
    Otherwise, returns a comma-separated list of all tables in the specified database.
    
    Args:
        database_name (str): The name of the database (or schema in postgres) to target.
        table_name (str, optional): Specific table to inspect. Defaults to None.
        db_type (str, optional): The database engine to connect to. Defaults to "mysql".
        
    Returns:
        str: Structured text summary of the table schema or a comma-separated list of tables.
             Returns explicit error message if an exception occurs.
    """
    try:
        engine = _get_db_engine(db_type)
        inspector = inspect(engine)
        
        target_schema = database_name

        if table_name:
            # Fetch structured info about the isolated table
            columns = inspector.get_columns(table_name, schema=target_schema)
            if not columns:
                return f"Table '{table_name}' does not exist in '{database_name}' or is inaccessible."
                
            pk = inspector.get_pk_constraint(table_name, schema=target_schema)
            fks = inspector.get_foreign_keys(table_name, schema=target_schema)
            
            output = [f"Table: {table_name}"]
            output.append("Columns:")
            for col in columns:
                output.append(f"  - {col['name']} ({str(col['type'])})")
                
            output.append("Primary Key:")
            if pk and pk.get('constrained_columns'):
                output.append(f"  - {', '.join(pk['constrained_columns'])}")
            else:
                output.append("  - None")
                
            output.append("Foreign Keys:")
            if fks:
                for fk in fks:
                    output.append(f"  - {', '.join(fk['constrained_columns'])} -> {fk['referred_table']}.{', '.join(fk['referred_columns'])}")
            else:
                output.append("  - None")
                
            return "\n".join(output)
        else:
            # Fetch all tables in the database/schema
            tables = inspector.get_table_names(schema=target_schema)
            if not tables:
                return f"No tables found in database/schema '{database_name}'."
            return f"Tables in '{database_name}': " + ", ".join(tables)
            
    except Exception as e:
        return f"Error fetching schema: {str(e)}"

@tool
def execute_read_query(database_name: str, sql_query: str, db_type: str = "mysql") -> str:
    """
    Executes a read-only query or profiling diagnostic against a specific database.
    Automatically enforces a LIMIT 100 on execution result.
    
    Args:
        database_name (str): The name of the database/schema to run the query against.
        sql_query (str): The SQL query string to execute.
        db_type (str, optional): The database engine to connect to. Defaults to "mysql".
        
    Returns:
        str: Formatted rows as a scannable Markdown table representing query results, or an explicit error message.
    """
    try:
        engine = _get_db_engine(db_type)
        with engine.connect() as conn:
            set_database_context(conn, db_type, database_name)
            
            # Enforce simplistic LIMIT requirement to prevent overflow
            lower_query = sql_query.lower()
            if "limit" not in lower_query:
                # Add limit to end of statement
                clean_query = sql_query.strip().rstrip(";")
                sql_query = f"{clean_query} LIMIT 100;"
                
            result = conn.execute(text(sql_query))
            conn.commit()
            
            if not result.returns_rows:
                return "Query executed successfully, but returned no rows."
                
            rows = result.fetchall()
            keys = list(result.keys())
            
            if not rows:
                return "0 rows returned."
                
            # Markdown table formatting
            header = "| " + " | ".join([str(k) for k in keys]) + " |"
            separator = "| " + " | ".join(["---"] * len(keys)) + " |"
            
            row_strs = []
            for row in rows:
                row_strs.append("| " + " | ".join([str(r).replace("|", "\\|") for r in row]) + " |")
                
            return "\n".join([header, separator] + row_strs)
            
    except Exception as e:
        return f"Error executing read query: {str(e)}"

@tool
def execute_admin_command(database_name: str, ddl_statement: str, db_type: str = "mysql") -> str:
    """
    Executes administrative and schema-modifying tasks (e.g., CREATE INDEX, ALTER TABLE, OPTIMIZE).
    Commits the transaction upon success.
    
    Args:
        database_name (str): The name of the database/schema to run the command against.
        ddl_statement (str): The DDL/Admin SQL command to execute.
        db_type (str, optional): The database engine to connect to. Defaults to "mysql".
        
    Returns:
        str: Success message or the exact database error string.
    """
    try:
        engine = _get_db_engine(db_type)
        # Use AUTOCOMMIT isolation level to support commands like CREATE DATABASE or VACUUM
        # that cannot be executed inside a transaction block in PostgreSQL.
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            set_database_context(conn, db_type, database_name)
            conn.execute(text(ddl_statement))
            
        return f"Admin command executed successfully on {db_type} database '{database_name}'."
    except Exception as e:
        return f"Error executing admin command: {str(e)}"

@tool
def execute_write_query(database_name: str, sql_query: str, db_type: str = "mysql") -> str:
    """
    Executes Data Manipulation Language (DML) operations such as INSERT, UPDATE, or DELETE.
    Automatically commits the transaction and returns the number of rows affected.
    
    Args:
        database_name (str): The name of the database/schema to run the query against.
        sql_query (str): The SQL DML string to execute.
        db_type (str, optional): The database engine to connect to. Defaults to "mysql".
        
    Returns:
        str: Success message indicating the number of affected rows, or an explicit error message.
    """
    try:
        engine = _get_db_engine(db_type)
        with engine.begin() as conn:
            set_database_context(conn, db_type, database_name)
            result = conn.execute(text(sql_query))
            
        return f"Write query executed successfully on {db_type} database '{database_name}'. Rows affected: {result.rowcount}"
    except Exception as e:
        return f"Error executing write query: {str(e)}"
