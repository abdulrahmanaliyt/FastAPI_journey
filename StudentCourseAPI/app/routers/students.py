from typing import Literal

from fastapi import (
    Query,
    Depends,
    File,
    APIRouter,
    HTTPException,
    status,
    UploadFile
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.student import Student
from app.models.user import User
from app.schemas.student import StudentCreate, StudentResponse
from app.schemas.common import APIResponse
from app.core.responses import success_response
from app.services.file_service import (
    save_student_document,
    get_student_document
)
from app.services.student_service import (
    get_all_students,
    get_student_by_id,
    create_student,
    create_my_student_profile,
    get_my_student_profile,
    StudentProfileAlreadyExists,
    StudentProfileNotFound
)
from app.core.dependencies import (
    get_db,
    require_admin,
    get_current_user
)


router = APIRouter(
    prefix="/students",
    tags=["Students"]
)


# Admin only: Get all students
@router.get(
    "",
    response_model=APIResponse,
    summary="Get all students",
    description="Retrieve students with pagination, searching, filtering, and sorting. Admin access required.",
    response_description="List of student records",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Admin access required"}
    }
)
def get_students(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None, min_length=1),
    name: str | None = Query(default=None, min_length=1),
    sort_by: Literal["id", "name"] = "id",
    sort_order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    students = get_all_students(
        db=db,
        skip=skip,
        limit=limit,
        search=search,
        name=name,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return success_response(
        message="Successfully retrieved all students data",
        data=students
    )


# Admin only: Create a student
@router.post(
    "",
    response_model=APIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a student",
    description="Create a new student record. Only administrators can use this endpoint.",
    response_description="Successfully created student",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Admin access required"},
        409: {"description": "Student creation conflict"}
    }
)
def add_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    try:
        new_student = create_student(db, student_data.name)
        return success_response(
            message="Student created successfully.",
            data=new_student
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )


# Create your own student profile
@router.post(
    "/me",
    response_model=APIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create my student profile",
    description="Create a student profile associated with the currently authenticated user.",
    response_description="Successfully created student profile",
    responses={
        401: {"description": "Authentication required"},
        409: {"description": "Student profile already exists"}
    }
)
def create_my_profile(
    student_data: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        new_student = create_my_student_profile(
            db=db,
            user_id=current_user.id,
            name=student_data.name
        )
        return success_response(
            message="Your student profile created successfully",
            data=new_student
        )

    except StudentProfileAlreadyExists as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )


# Get your own student profile
@router.get(
    "/me",
    response_model=APIResponse,
    summary="Get my student profile",
    description="Retrieve the student profile belonging to the currently authenticated user.",
    response_description="Student profile",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Student profile not found"}
    }
)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        students = get_my_student_profile(
            db=db,
            user_id=current_user.id
        )
        return success_response(
            message="Students retrieved successfully",
            data=students
        )

    except StudentProfileNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )


# Upload a document for the authenticated student's profile
@router.post(
    "/me/documents",
    response_model=APIResponse,
    summary="Upload a student document",
    description="Upload a PDF or image document for the authenticated student's profile."
)
def upload_my_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    document = save_student_document(current_user.id, file)
    return success_response("Document uploaded successfully", document)


# Download a document belonging to the authenticated student
@router.get(
    "/me/documents/{file_id}",
    summary="Download a student document",
    description="Download a document belonging to the authenticated student."
)
def download_my_document(
    file_id: str,
    current_user: User = Depends(get_current_user)
):
    file_path, content_type = get_student_document(current_user.id, file_id)
    return FileResponse(
        path=file_path,
        media_type=content_type,
        filename=file_path.name
    )


# Any authenticated user: Get student by ID
@router.get(
    "/{student_id}",
    response_model=APIResponse,
    summary="Get student by ID",
    description="Retrieve a student by ID. Users can only access their own student profile.",
    response_description="Student record",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Student not found or access not permitted"}
    }
)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    student = get_student_by_id(
        db=db,
        student_id=student_id,
        user_id=current_user.id
    )

    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )

    return success_response(
        message="Students retrieved successfully",
        data=student
    )