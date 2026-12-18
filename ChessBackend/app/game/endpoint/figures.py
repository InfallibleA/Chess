from dishka import FromDishka
from dishka.integrations.fastapi import inject
from fastapi import APIRouter, Depends

from app.auth.dependencies import bearer_scheme
from app.game.schema.figure import FigureResponseSchema
from app.game.service.game_service import GameService
from app.users.schema.users import UserResponseSchema

router = APIRouter(
    prefix="/figures",
    tags=["figures"],
    dependencies=[Depends(bearer_scheme)],
)


@router.get("", summary="Справочник шахматных фигур")
@inject
async def get_figures(
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> list[FigureResponseSchema]:
    return await game_service.get_figures()
