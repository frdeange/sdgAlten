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


@app.function_name(name="validate_excel_blob")
@app.blob_trigger(
    arg_name="inputblob",
    path="input-excels/{name}",
    connection="AzureWebJobsStorage",
)
@app.blob_output(
    arg_name="outputblob",
    path="output-excels/{name}",
    connection="AzureWebJobsStorage",
)
def validate_excel_blob(inputblob: func.InputStream, outputblob: func.Out[bytes]):
    """Trigger on blob upload to input-excels/, validate, write to output-excels/."""
    blob_name = inputblob.name
    logging.info("Blob trigger: processing '%s' (%d bytes).", blob_name, inputblob.length or 0)

    data = inputblob.read()
    try:
        wb = load_workbook(data)
    except Exception:
        logging.exception("Failed to load workbook from blob '%s'.", blob_name)
        return

    results = validate_workbook(wb, VALIDATION_RULES)
    mark_errors(wb, results)
    output_bytes = save_workbook(wb)

    summary = build_summary(results)
    logging.info(
        "Blob validation complete for '%s' — %d errors, %d warnings.",
        blob_name, summary["total_errors"], summary["total_warnings"],
    )

    outputblob.set(output_bytes)
