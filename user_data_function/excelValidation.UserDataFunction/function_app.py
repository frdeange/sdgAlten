"""Fabric User Data Function — excelValidation.

Validates Excel files stored in OneLake and returns marked results.
Uses the Fabric UDF pattern (typed parameters/return, not HTTP req/res).
"""

import base64
import json
import logging

import fabric.functions as fn

from excel.processor import load_workbook, mark_errors, save_workbook, build_summary
from validators.engine import validate_workbook
from validators.rules import VALIDATION_RULES

udf = fn.UserDataFunctions()


@udf.function()
def validate_excel(fileBase64: str) -> str:
    """Receive a base64-encoded Excel file, validate it, and return result.

    Args:
        fileBase64: Base64-encoded .xlsx file content.

    Returns:
        JSON string with 'file_base64' (validated Excel) and 'summary'.
    """
    logging.info("Fabric UDF: validate_excel invoked.")

    try:
        body = base64.b64decode(fileBase64)
    except Exception:
        logging.exception("Failed to decode base64 input.")
        return json.dumps({"error": "Invalid base64 input."})

    try:
        wb = load_workbook(body)
    except Exception:
        logging.exception("Failed to load workbook from decoded bytes.")
        return json.dumps({"error": "Invalid Excel file."})

    results = validate_workbook(wb, VALIDATION_RULES)
    mark_errors(wb, results)
    output_bytes = save_workbook(wb)
    summary = build_summary(results)

    logging.info(
        "Validation complete — %d errors, %d warnings.",
        summary["total_errors"],
        summary["total_warnings"],
    )

    return json.dumps({
        "file_base64": base64.b64encode(output_bytes).decode("utf-8"),
        "summary": summary,
    })


@udf.function()
def validate_excel_onelake(workspaceId: str, lakehouseId: str, filePath: str) -> str:
    """Read an Excel from OneLake, validate, and write the result back.

    Args:
        workspaceId: Fabric workspace GUID.
        lakehouseId: Lakehouse item GUID.
        filePath: Path relative to lakehouse Files root, e.g. 'input-excels/myfile.xlsx'.

    Returns:
        JSON string with status, paths, and validation summary.
    """
    logging.info("Fabric UDF: validate_excel_onelake invoked.")

    from onelake import download_file, upload_file

    try:
        data = download_file(workspaceId, lakehouseId, filePath)
    except Exception as e:
        logging.exception("Failed to download '%s' from OneLake.", filePath)
        return json.dumps({
            "error": f"Failed to download file from OneLake: {filePath}",
            "detail": str(e),
        })

    try:
        wb = load_workbook(data)
    except Exception:
        logging.exception("Failed to parse Excel from OneLake file '%s'.", filePath)
        return json.dumps({"error": "Invalid Excel file."})

    results = validate_workbook(wb, VALIDATION_RULES)
    mark_errors(wb, results)
    output_bytes = save_workbook(wb)
    summary = build_summary(results)

    output_path = filePath.replace("input-excels/", "output-excels/", 1)
    try:
        upload_file(workspaceId, lakehouseId, output_path, output_bytes)
    except Exception:
        logging.exception("Failed to upload result to OneLake '%s'.", output_path)
        return json.dumps({
            "error": f"Failed to upload result to OneLake: {output_path}",
        })

    logging.info(
        "OneLake validation complete — %d errors, %d warnings. Output: %s",
        summary["total_errors"],
        summary["total_warnings"],
        output_path,
    )

    return json.dumps({
        "status": "ok",
        "input_path": filePath,
        "output_path": output_path,
        "summary": summary,
    })
