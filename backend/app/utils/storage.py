"""
Storage utilities for local file management
MANDATORY: All files stored locally, NOT in database
"""
import os
import shutil
from pathlib import Path
from typing import Optional, BinaryIO
from fastapi import UploadFile, HTTPException
import structlog

from app.core.config import settings, get_storage_paths

logger = structlog.get_logger()


class StorageManager:
    """Manages local file storage"""
    
    def __init__(self):
        self.paths = get_storage_paths()
    
    def validate_storage_path(self, path: str) -> tuple[bool, str]:
        """
        Validate storage path
        Returns: (is_valid, error_message)
        """
        if not path:
            return False, "Storage path is required"
        
        path_obj = Path(path)
        
        # Check if exists
        if not path_obj.exists():
            try:
                path_obj.mkdir(parents=True, exist_ok=True, mode=0o750)
            except PermissionError:
                return False, f"Permission denied: Cannot create {path}"
            except Exception as e:
                return False, f"Error creating path: {str(e)}"
        
        # Check if writable
        if not os.access(path, os.W_OK):
            return False, f"Path is not writable: {path}"
        
        # Check if readable
        if not os.access(path, os.R_OK):
            return False, f"Path is not readable: {path}"
        
        return True, ""
    
    def ensure_storage_paths(self) -> dict:
        """Ensure all storage directories exist with correct permissions"""
        errors = []
        
        for name, path_str in self.paths.items():
            is_valid, error = self.validate_storage_path(path_str)
            if not is_valid:
                errors.append(f"{name}: {error}")
                logger.error("Storage path validation failed", path=path_str, error=error)
            else:
                logger.info("Storage path validated", name=name, path=path_str)
        
        if errors:
            raise RuntimeError(f"Storage path validation failed: {'; '.join(errors)}")
        
        return self.paths
    
    def save_employee_photo(
        self,
        employee_code: str,
        file: UploadFile,
        delete_existing: bool = True
    ) -> str:
        """
        Save employee photo
        Returns: relative path from storage base
        """
        # Ensure directory exists
        photos_dir = Path(self.paths["employees_photos"])
        photos_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
        
        # Generate filename
        ext = Path(file.filename).suffix.lower() if file.filename else ".jpg"
        filename = f"{employee_code}{ext}"
        file_path = photos_dir / filename
        
        # Delete existing if requested
        if delete_existing:
            # Find existing files with same employee code
            for existing_file in photos_dir.glob(f"{employee_code}.*"):
                existing_file.unlink()
        
        # Save file
        try:
            with open(file_path, "wb") as f:
                shutil.copyfileobj(file.file, f)
            
            # Set permissions
            os.chmod(file_path, 0o644)
            
            # Return relative path
            relative_path = os.path.relpath(file_path, self.paths["base"])
            logger.info("Employee photo saved", employee_code=employee_code, path=relative_path)
            return relative_path
            
        except Exception as e:
            logger.error("Failed to save employee photo", employee_code=employee_code, error=str(e))
            raise HTTPException(status_code=500, detail=f"Failed to save photo: {str(e)}")
    
    def get_employee_photo_path(self, employee_code: str) -> Optional[Path]:
        """Get employee photo path if exists"""
        photos_dir = Path(self.paths["employees_photos"])
        # Try common extensions
        for ext in [".jpg", ".jpeg", ".png", ".gif"]:
            photo_path = photos_dir / f"{employee_code}{ext}"
            if photo_path.exists():
                return photo_path
        return None
    
    def save_document_attachment(
        self,
        document_id: int,
        file: UploadFile
    ) -> str:
        """
        Save document attachment
        Returns: relative path from storage base
        """
        # Ensure directory exists
        attachments_dir = Path(self.paths["leaves_attachments"])
        attachments_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
        
        # Generate filename
        original_name = file.filename or "attachment"
        ext = Path(original_name).suffix
        filename = f"doc_{document_id}_{original_name}"
        file_path = attachments_dir / filename
        
        # Save file
        try:
            with open(file_path, "wb") as f:
                shutil.copyfileobj(file.file, f)
            
            # Set permissions
            os.chmod(file_path, 0o644)
            
            # Return relative path
            relative_path = os.path.relpath(file_path, self.paths["base"])
            logger.info("Document attachment saved", document_id=document_id, path=relative_path)
            return relative_path
            
        except Exception as e:
            logger.error("Failed to save document attachment", document_id=document_id, error=str(e))
            raise HTTPException(status_code=500, detail=f"Failed to save attachment: {str(e)}")
    
    def save_export_file(self, filename: str, content: bytes) -> str:
        """
        Save exported file (CSV/Excel)
        Returns: relative path from storage base
        """
        # Ensure directory exists
        exports_dir = Path(self.paths["exports"])
        exports_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
        
        file_path = exports_dir / filename
        
        try:
            with open(file_path, "wb") as f:
                f.write(content)
            
            # Set permissions
            os.chmod(file_path, 0o644)
            
            # Return relative path
            relative_path = os.path.relpath(file_path, self.paths["base"])
            logger.info("Export file saved", filename=filename, path=relative_path)
            return relative_path
            
        except Exception as e:
            logger.error("Failed to save export file", filename=filename, error=str(e))
            raise HTTPException(status_code=500, detail=f"Failed to save export: {str(e)}")
    
    def get_file_path(self, relative_path: str) -> Path:
        """Get full file path from relative path"""
        return Path(self.paths["base"]) / relative_path
    
    def delete_file(self, relative_path: str) -> bool:
        """Delete file by relative path"""
        try:
            file_path = self.get_file_path(relative_path)
            if file_path.exists():
                file_path.unlink()
                logger.info("File deleted", path=relative_path)
                return True
            return False
        except Exception as e:
            logger.error("Failed to delete file", path=relative_path, error=str(e))
            return False


# Global storage manager instance
storage_manager = StorageManager()
