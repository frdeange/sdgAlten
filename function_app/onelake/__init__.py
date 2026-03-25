"""OneLake client — read and write files via the ADLS Gen2-compatible API."""

import logging

from azure.identity import ManagedIdentityCredential
from azure.storage.filedatalake import DataLakeServiceClient

ONELAKE_ENDPOINT = "https://onelake.dfs.fabric.microsoft.com"


def _normalize_path(file_path: str) -> str:
    """Strip whitespace, zero-width chars, and the leading /Files/ prefix."""
    path = file_path.strip(" \t\n\r\u200b\u200c\u200d\ufeff").lstrip("/")
    if path.startswith("Files/"):
        path = path[len("Files/"):]
    return path


def _get_service_client() -> DataLakeServiceClient:
    """Authenticate to OneLake using the Function App's System Assigned Managed Identity."""
    credential = ManagedIdentityCredential()
    return DataLakeServiceClient(account_url=ONELAKE_ENDPOINT, credential=credential)


def download_file(workspace_id: str, lakehouse_id: str, file_path: str) -> bytes:
    """Download a file from OneLake and return its bytes.

    Args:
        workspace_id: Fabric workspace GUID
        lakehouse_id: Lakehouse item GUID
        file_path: Path relative to the lakehouse Files root, e.g. "input-excels/test.xlsx"
    """
    file_path = _normalize_path(file_path)
    client = _get_service_client()
    fs_client = client.get_file_system_client(workspace_id)
    full_path = f"{lakehouse_id}.Lakehouse/Files/{file_path}"
    file_client = fs_client.get_file_client(full_path)

    logging.info("OneLake: downloading '%s' from workspace=%s, lakehouse=%s",
                 file_path, workspace_id, lakehouse_id)

    download = file_client.download_file()
    return download.readall()


def upload_file(workspace_id: str, lakehouse_id: str, file_path: str, data: bytes) -> None:
    """Upload bytes to a file in OneLake.

    Args:
        workspace_id: Fabric workspace GUID
        lakehouse_id: Lakehouse item GUID
        file_path: Path relative to the lakehouse Files root, e.g. "output-excels/test.xlsx"
        data: File content as bytes
    """
    file_path = _normalize_path(file_path)
    client = _get_service_client()
    fs_client = client.get_file_system_client(workspace_id)
    full_path = f"{lakehouse_id}.Lakehouse/Files/{file_path}"
    file_client = fs_client.get_file_client(full_path)

    logging.info("OneLake: uploading '%s' (%d bytes) to workspace=%s, lakehouse=%s",
                 file_path, len(data), workspace_id, lakehouse_id)

    file_client.upload_data(data, overwrite=True)
