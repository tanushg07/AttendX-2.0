"""
Database Management Utility - Query and manage attendance database
"""

import sys
import argparse
from datetime import date, datetime, timedelta
from attendance_database import AttendanceDatabase
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def show_today(db: AttendanceDatabase):
    """Show today's attendance."""
    logger.info("\n" + "="*70)
    logger.info(f"TODAY'S ATTENDANCE - {date.today().isoformat()}")
    logger.info("="*70)
    
    records = db.get_today_attendance()
    
    if not records:
        logger.info("No attendance records for today")
    else:
        logger.info(f"\nTotal records: {len(records)}\n")
        logger.info(f"{'Person':<20} {'Time':<12} {'Confidence':<12} {'Source':<10}")
        logger.info("-"*70)
        
        for record in records:
            logger.info(
                f"{record['person_name']:<20} "
                f"{record['time']:<12} "
                f"{record['confidence_score']:>6.1f}%     "
                f"{record['source']:<10}"
            )
    
    logger.info("="*70 + "\n")


def show_date(db: AttendanceDatabase, target_date: str):
    """Show attendance for specific date."""
    logger.info("\n" + "="*70)
    logger.info(f"ATTENDANCE FOR {target_date}")
    logger.info("="*70)
    
    records = db.get_date_attendance(target_date)
    
    if not records:
        logger.info(f"No attendance records for {target_date}")
    else:
        logger.info(f"\nTotal records: {len(records)}\n")
        logger.info(f"{'Person':<20} {'Time':<12} {'Confidence':<12} {'Source':<10}")
        logger.info("-"*70)
        
        for record in records:
            logger.info(
                f"{record['person_name']:<20} "
                f"{record['time']:<12} "
                f"{record['confidence_score']:>6.1f}%     "
                f"{record['source']:<10}"
            )
    
    logger.info("="*70 + "\n")


def show_person(db: AttendanceDatabase, person_name: str):
    """Show statistics for a person."""
    logger.info("\n" + "="*70)
    logger.info(f"STATISTICS FOR: {person_name}")
    logger.info("="*70)
    
    stats = db.get_person_stats(person_name)
    
    if not stats:
        logger.info(f"No records found for {person_name}")
    else:
        logger.info(f"\nName: {stats['name']}")
        logger.info(f"Total recognitions: {stats['total_recognitions']}")
        logger.info(f"Unique days: {stats.get('unique_days', 0)}")
        logger.info(f"Average confidence: {stats.get('avg_confidence', 0):.1f}%")
        logger.info(f"First seen: {stats.get('first_seen', 'N/A')}")
        logger.info(f"Last seen: {stats['last_seen']}")
        logger.info(f"Created: {stats['created_date']}")
    
    logger.info("="*70 + "\n")


def show_all_persons(db: AttendanceDatabase):
    """Show all recognized persons."""
    logger.info("\n" + "="*70)
    logger.info("ALL RECOGNIZED PERSONS")
    logger.info("="*70)
    
    persons = db.get_all_persons()
    
    if not persons:
        logger.info("No persons in database")
    else:
        logger.info(f"\nTotal persons: {len(persons)}\n")
        logger.info(f"{'Name':<20} {'Total Recognitions':<20} {'Last Seen':<25}")
        logger.info("-"*70)
        
        for person in persons:
            logger.info(
                f"{person['name']:<20} "
                f"{person['total_recognitions']:<20} "
                f"{person['last_seen']:<25}"
            )
    
    logger.info("="*70 + "\n")


def export_csv(db: AttendanceDatabase, target_date: str, output_file: str):
    """Export attendance to CSV."""
    logger.info(f"\nExporting attendance for {target_date}...")
    
    try:
        result = db.export_attendance_csv(target_date, output_file)
        logger.info(f"✓ Exported to: {result}\n")
    except Exception as e:
        logger.error(f"✗ Export failed: {e}\n")


def show_summary(db: AttendanceDatabase, days: int):
    """Show attendance summary for last N days."""
    end_date = date.today()
    start_date = end_date - timedelta(days=days-1)
    
    logger.info("\n" + "="*70)
    logger.info(f"ATTENDANCE SUMMARY ({start_date} to {end_date})")
    logger.info("="*70)
    
    summary = db.get_attendance_summary(
        start_date.isoformat(),
        end_date.isoformat()
    )
    
    if not summary or not summary.get('summary'):
        logger.info("No attendance records in this period")
    else:
        data = summary['summary']
        logger.info(f"\nTotal persons: {len(data)}\n")
        logger.info(f"{'Person':<20} {'Days Present':<15} {'Total Scans':<15} {'Avg Conf %':<12}")
        logger.info("-"*70)
        
        for row in data:
            logger.info(
                f"{row['person_name']:<20} "
                f"{row['days_present']:<15} "
                f"{row['total_recognitions']:<15} "
                f"{row['avg_confidence']:>6.1f}%"
            )
    
    logger.info("="*70 + "\n")


def show_stats(db: AttendanceDatabase):
    """Show database statistics."""
    logger.info("\n" + "="*70)
    logger.info("DATABASE STATISTICS")
    logger.info("="*70)
    
    stats = db.get_database_stats()
    
    logger.info(f"\nDatabase file: {stats.get('database_path', 'N/A')}")
    logger.info(f"Database size: {stats.get('database_size_kb', 0):.2f} KB")
    logger.info(f"Total records: {stats.get('total_records', 0)}")
    logger.info(f"Total persons: {stats.get('total_persons', 0)}")
    logger.info(f"Today's records: {stats.get('today_records', 0)}")
    
    logger.info("="*70 + "\n")


def backup_db(db: AttendanceDatabase):
    """Create database backup."""
    logger.info("\nCreating database backup...")
    
    try:
        backup_file = db.backup_database()
        logger.info(f"✓ Backup created: {backup_file}\n")
    except Exception as e:
        logger.error(f"✗ Backup failed: {e}\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Attendance Database Management Utility',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s today                     Show today's attendance
  %(prog)s date 2025-11-08           Show attendance for specific date
  %(prog)s person DHANUSH            Show person statistics
  %(prog)s list                      List all recognized persons
  %(prog)s summary 7                 Show 7-day summary
  %(prog)s export                    Export today to CSV
  %(prog)s export 2025-11-08         Export specific date to CSV
  %(prog)s stats                     Show database statistics
  %(prog)s backup                    Create database backup
        """
    )
    
    parser.add_argument(
        'command',
        choices=['today', 'date', 'person', 'list', 'summary', 'export', 'stats', 'backup'],
        help='Command to execute'
    )
    parser.add_argument(
        'args',
        nargs='*',
        help='Command arguments'
    )
    parser.add_argument(
        '--db-file',
        type=str,
        default='attendance.db',
        help='Database file path (default: attendance.db)'
    )
    
    args = parser.parse_args()
    
    # Initialize database
    try:
        db = AttendanceDatabase(args.db_file)
    except Exception as e:
        logger.error(f"Failed to open database: {e}")
        return 1
    
    # Execute command
    try:
        if args.command == 'today':
            show_today(db)
        
        elif args.command == 'date':
            if not args.args:
                logger.error("Usage: manage_attendance.py date YYYY-MM-DD")
                return 1
            show_date(db, args.args[0])
        
        elif args.command == 'person':
            if not args.args:
                logger.error("Usage: manage_attendance.py person NAME")
                return 1
            show_person(db, ' '.join(args.args))
        
        elif args.command == 'list':
            show_all_persons(db)
        
        elif args.command == 'summary':
            days = 7
            if args.args:
                try:
                    days = int(args.args[0])
                except ValueError:
                    logger.error("Days must be a number")
                    return 1
            show_summary(db, days)
        
        elif args.command == 'export':
            target_date = date.today().isoformat()
            output_file = None
            
            if args.args:
                target_date = args.args[0]
            if len(args.args) > 1:
                output_file = args.args[1]
            
            export_csv(db, target_date, output_file)
        
        elif args.command == 'stats':
            show_stats(db)
        
        elif args.command == 'backup':
            backup_db(db)
        
    except Exception as e:
        logger.error(f"Error executing command: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
