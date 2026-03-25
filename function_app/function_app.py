"""Azure Function entry point — HTTP and Blob triggers for Excel validation."""

import json
import logging

import azure.functions as func

from excel.processor import load_workbook, mark_errors, save_workbook, build_summary
from validators.engine import validate_workbook
from validators.rules import VALIDATION_RULES

app = func.FunctionApp()

EXCEL_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


@app.function_name(name="validate_excel_http")
@app.route(route="validate-excel", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def validate_excel_http(req: func.HttpRequest) -> func.HttpResponse:
    """Receive an Excel file, validate it, and return the marked Excel."""
    logging.info("HTTP trigger: validate_excel_http invoked.")

    body = req.get_body()
    if not body:
        return func.HttpResponse("No file provided in request body.", status_code=400)

    try:
        wb = load_workbook(body)
    except Exception:
        logging.exception("Failed to load workbook from request body.")
        return func.HttpResponse(
            "Invalid Excel file. Could not parse the uploaded file.",
            status_code=400,
        )

    results = validate_workbook(wb, VALIDATION_RULES)
    mark_errors(wb, results)
    output_bytes = save_workbook(wb)

    summary = build_summary(results)
    logging.info("Validation complete — %d errors, %d warnings.",
                 summary["total_errors"], summary["total_warnings"])

    return func.HttpResponse(
        body=output_bytes,
        status_code=200,
        mimetype=EXCEL_CONTENT_TYPE,
        headers={
            "Content-Disposition": "attachment; filename=validated_output.xlsx",
            "X-Validation-Summary": json.dumps(summary),
        },
    )


@app.function_name(name="validate_excel_onelake")
@app.route(route="validate-excel-onelake", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def validate_excel_onelake(req: func.HttpRequest) -> func.HttpResponse:
    """Receive a JSON payload with OneLake file info, validate, and write result back.

    Expected JSON body:
    {
        "workspace_id": "<GUID>",
        "lakehouse_id": "<GUID>",
        "file_path": "input-excels/myfile.xlsx"
    }
    """
    logging.info("HTTP trigger: validate_excel_onelake invoked.")

    # Parse JSON body
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse("Invalid JSON body.", status_code=400)

    import re
    _clean = re.compile(r'[\u200b\u200c\u200d\ufeff\u00a0]')
    workspace_id = _clean.sub('', (body.get("workspace_id") or "")).strip()
    lakehouse_id = _clean.sub('', (body.get("lakehouse_id") or "")).strip()
    file_path = _clean.sub('', (body.get("file_path") or "")).strip()

    logging.info("Sanitised inputs — workspace_id=%r, lakehouse_id=%r, file_path=%r",
                 workspace_id, lakehouse_id, file_path)

    if not all([workspace_id, lakehouse_id, file_path]):
        return func.HttpResponse(
            json.dumps({"error": "Missing required fields: workspace_id, lakehouse_id, file_path"}),
            status_code=400,
            mimetype="application/json",
        )

    # Download from OneLake
    from onelake import download_file, upload_file

    try:
        data = download_file(workspace_id, lakehouse_id, file_path)
    except Exception as e:
        logging.exception("Failed to download '%s' from OneLake.", file_path)
        return func.HttpResponse(
            json.dumps({"error": f"Failed to download file from OneLake: {file_path}", "detail": str(e)}),
            status_code=500,
            mimetype="application/json",
        )

    # Validate
    try:
        wb = load_workbook(data)
    except Exception:
        logging.exception("Failed to parse Excel from OneLake file '%s'.", file_path)
        return func.HttpResponse(
            json.dumps({"error": "Invalid Excel file."}),
            status_code=400,
            mimetype="application/json",
        )

    results = validate_workbook(wb, VALIDATION_RULES)
    mark_errors(wb, results)
    output_bytes = save_workbook(wb)
    summary = build_summary(results)

    # Upload result to OneLake (input-excels/x.xlsx → output-excels/x.xlsx)
    output_path = file_path.replace("input-excels/", "output-excels/", 1)
    try:
        upload_file(workspace_id, lakehouse_id, output_path, output_bytes)
    except Exception:
        logging.exception("Failed to upload result to OneLake '%s'.", output_path)
        return func.HttpResponse(
            json.dumps({"error": f"Failed to upload result to OneLake: {output_path}"}),
            status_code=500,
            mimetype="application/json",
        )

    logging.info("OneLake validation complete — %d errors, %d warnings. Output: %s",
                 summary["total_errors"], summary["total_warnings"], output_path)

    return func.HttpResponse(
        json.dumps({
            "status": "ok",
            "input_path": file_path,
            "output_path": output_path,
            "summary": summary,
        }),
        status_code=200,
        mimetype="application/json",
    )
# ── Blob trigger (disabled for now — requires EventGrid setup) ──────
# Uncomment when Event Grid subscription is configured on the Storage Account.
#
# @app.function_name(name="validate_excel_blob")
# @app.blob_trigger(
#     arg_name="inputblob",
#     path="input-excels/{name}",
#     connection="AzureWebJobsStorage",
#     source="EventGrid",
# )
# @app.blob_output(
#     arg_name="outputblob",
#     path="output-excels/{name}",
#     connection="AzureWebJobsStorage",
# )
# def validate_excel_blob(inputblob: func.InputStream, outputblob: func.Out[bytes]):
#     """Trigger on blob upload to input-excels/, validate, write to output-excels/."""
#     blob_name = inputblob.name
#     logging.info("Blob trigger: processing '%s' (%d bytes).", blob_name, inputblob.length or 0)
#
#     data = inputblob.read()
#     try:
#         wb = load_workbook(data)
#     except Exception:
#         logging.exception("Failed to load workbook from blob '%s'.", blob_name)
#         return
#
#     results = validate_workbook(wb, VALIDATION_RULES)
#     mark_errors(wb, results)
#     output_bytes = save_workbook(wb)
#
#     summary = build_summary(results)
#     logging.info(
#         "Blob validation complete for '%s' — %d errors, %d warnings.",
#         blob_name, summary["total_errors"], summary["total_warnings"],
#     )
#
#     outputblob.set(output_bytes)

    outputblob.set(output_bytes)
