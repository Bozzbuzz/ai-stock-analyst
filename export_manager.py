import os
import json
import logging
import pandas as pd
from datetime import datetime
from config import OUTPUT_DIR

logger = logging.getLogger("scanner.export")

class ExportManager:
    def __init__(self):
        if not os.path.exists(OUTPUT_DIR):
            os.makedirs(OUTPUT_DIR)

    def export_results(self, results: list) -> dict:
        if not results:
            logger.warning("No results to export.")
            return {}

        # Convert list of dicts to DataFrame
        df = pd.DataFrame(results)
        
        # Format timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        paths = {}
        
        # 1. Export to JSON
        json_path = os.path.join(OUTPUT_DIR, f"scan_results_{timestamp}.json")
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=4)
            paths["json"] = json_path
            logger.info(f"Successfully exported JSON to {json_path}")
        except Exception as e:
            logger.error(f"Failed to export JSON: {str(e)}")

        # 2. Export to CSV
        csv_path = os.path.join(OUTPUT_DIR, f"scan_results_{timestamp}.csv")
        try:
            df.to_csv(csv_path, index=False)
            paths["csv"] = csv_path
            logger.info(f"Successfully exported CSV to {csv_path}")
        except Exception as e:
            logger.error(f"Failed to export CSV: {str(e)}")

        # 3. Export to Excel (if openpyxl is installed)
        xlsx_path = os.path.join(OUTPUT_DIR, f"scan_results_{timestamp}.xlsx")
        try:
            # Check if openpyxl is available
            import openpyxl
            df.to_excel(xlsx_path, index=False, engine="openpyxl")
            paths["xlsx"] = xlsx_path
            logger.info(f"Successfully exported Excel to {xlsx_path}")
        except ImportError:
            logger.warning("Excel export skipped: 'openpyxl' module is not installed. Please run 'pip install openpyxl'")
        except Exception as e:
            logger.error(f"Failed to export Excel: {str(e)}")

        return paths
