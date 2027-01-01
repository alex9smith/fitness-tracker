from fastapi import APIRouter, HTTPException, Request, status

from app.outside import ServiceUnavailable
from app.places import service
from app.places.schemas import Place, PlaceSearch

router = APIRouter(prefix="/places", tags=["places"])


# Not a GET, because the server logs addresses of pages, and the text can be where someone lives.
@router.post("/search")
async def find(search: PlaceSearch, request: Request) -> list[Place]:
    """Addresses and other places that match the text."""
    try:
        return await service.find_places(request.app.state.photon, search.text)
    except ServiceUnavailable as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
