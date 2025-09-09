#!/usr/bin/env python3
"""
Database cleanup script for NextContact

This script helps clean up database issues related to enum types and tables
that might be causing migration problems.

Usage:
    python cleanup_db.py [--drop-enums] [--drop-tables] [--reset-migration]
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

try:
    from app.core.database import engine
    from app.core.config import settings
    import sqlalchemy as sa
    from sqlalchemy import text
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure all dependencies are installed: pip install -r requirements.txt")
    sys.exit(1)


async def check_database_state():
    """Check current database state"""
    print("🔍 Checking database state...")
    
    async with engine.begin() as conn:
        # Check if enums exist
        result = await conn.execute(text(
            "SELECT typname FROM pg_type WHERE typname IN ('triggertype', 'severitylevel')"
        ))
        enums = [row[0] for row in result.fetchall()]
        
        # Check if tables exist
        result = await conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename IN ('conversations', 'trigger_phrases')"
        ))
        tables = [row[0] for row in result.fetchall()]
        
        # Check migration history
        try:
            result = await conn.execute(text(
                "SELECT version_num FROM alembic_version"
            ))
            current_version = result.fetchone()
            current_version = current_version[0] if current_version else None
        except Exception:
            current_version = None
        
        print(f"📊 Database State:")
        print(f"  Enums: {enums}")
        print(f"  Tables: {tables}")
        print(f"  Current migration: {current_version}")
        
        return enums, tables, current_version


async def drop_enums():
    """Drop existing enum types"""
    print("🗑️  Dropping enum types...")
    
    async with engine.begin() as conn:
        try:
            await conn.execute(text("DROP TYPE IF EXISTS triggertype CASCADE"))
            print("  ✅ Dropped triggertype enum")
        except Exception as e:
            print(f"  ⚠️  Could not drop triggertype: {e}")
        
        try:
            await conn.execute(text("DROP TYPE IF EXISTS severitylevel CASCADE"))
            print("  ✅ Dropped severitylevel enum")
        except Exception as e:
            print(f"  ⚠️  Could not drop severitylevel: {e}")


async def drop_tables():
    """Drop existing tables"""
    print("🗑️  Dropping tables...")
    
    async with engine.begin() as conn:
        try:
            await conn.execute(text("DROP TABLE IF EXISTS trigger_phrases CASCADE"))
            print("  ✅ Dropped trigger_phrases table")
        except Exception as e:
            print(f"  ⚠️  Could not drop trigger_phrases: {e}")
        
        try:
            await conn.execute(text("DROP TABLE IF EXISTS conversations CASCADE"))
            print("  ✅ Dropped conversations table")
        except Exception as e:
            print(f"  ⚠️  Could not drop conversations: {e}")


async def reset_migration_history():
    """Reset migration history"""
    print("🔄 Resetting migration history...")
    
    async with engine.begin() as conn:
        try:
            await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
            print("  ✅ Reset migration history")
        except Exception as e:
            print(f"  ⚠️  Could not reset migration history: {e}")


async def main():
    """Main cleanup function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NextContact Database Cleanup')
    parser.add_argument('--drop-enums', action='store_true', help='Drop enum types')
    parser.add_argument('--drop-tables', action='store_true', help='Drop tables')
    parser.add_argument('--reset-migration', action='store_true', help='Reset migration history')
    parser.add_argument('--full-reset', action='store_true', help='Full database reset (all options)')
    
    args = parser.parse_args()
    
    if not any([args.drop_enums, args.drop_tables, args.reset_migration, args.full_reset]):
        # Just check state if no action specified
        await check_database_state()
        return
    
    print("🧹 NextContact Database Cleanup")
    print("===============================")
    
    # Show current state
    await check_database_state()
    print()
    
    if args.full_reset:
        args.drop_enums = True
        args.drop_tables = True
        args.reset_migration = True
    
    if args.drop_tables:
        await drop_tables()
        print()
    
    if args.drop_enums:
        await drop_enums()
        print()
    
    if args.reset_migration:
        await reset_migration_history()
        print()
    
    print("✅ Cleanup completed!")
    print("\nNext steps:")
    print("1. Run: alembic upgrade head")
    print("2. Check: python start_server.py")


if __name__ == "__main__":
    asyncio.run(main())