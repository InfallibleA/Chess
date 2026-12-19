from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import inject
from fastapi import APIRouter, Depends, Request, Response, status

from app.auth.dependencies import bearer_scheme, extract_bearer_token
from app.auth.filter import UserFiltersDep
from app.auth.schema.auth import (
    AuthProvidersResponseSchema,
    GoogleLoginSchema,
    LoginSchema,
    TokenResponseSchema,
)
from app.auth.service.auth import AuthService
from app.core.dependencies import PaginatorDep
from app.core.schemes import PaginatedSchema
from app.users.schema.users import (
    AdminUserSchema,
    UserCreateSchema,
    UserResponseSchema,
)
from app.users.service.users import UsersService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация пользователя (без авторизации)",
)
@inject
async def register(data: UserCreateSchema, auth_service: FromDishka[AuthService]) -> UserResponseSchema:
    return await auth_service.register(data=data)


@router.post("/login", summary="Получение JWT по логину и паролю")
@inject
async def login(data: LoginSchema, auth_service: FromDishka[AuthService]) -> TokenResponseSchema:
    return await auth_service.login(data=data)


@router.get("/providers", summary="Доступные способы внешней авторизации (Google OAuth)")
@inject
async def auth_providers(auth_service: FromDishka[AuthService]) -> AuthProvidersResponseSchema:
    return auth_service.get_providers()


@router.post("/google", summary="Вход или регистрация через Google ID Token")
@inject
async def login_with_google(
    data: GoogleLoginSchema,
    auth_service: FromDishka[AuthService],
) -> TokenResponseSchema:
    return await auth_service.login_with_google(data=data)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Завершение активной сессии на текущем устройстве",
    dependencies=[Depends(bearer_scheme)],
)
@inject
async def logout(
    request: Request,
    auth_service: FromDishka[AuthService],
) -> Response:
    await auth_service.logout(token=extract_bearer_token(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", summary="Текущий пользователь", dependencies=[Depends(bearer_scheme)])
@inject
async def me(user: FromDishka[UserResponseSchema]) -> UserResponseSchema:
    return user


@router.get(
    "/users",
    summary="Список пользователей: пагинация, фильтры по логину и роли (только админ)",
    dependencies=[Depends(bearer_scheme)],
)
@inject
async def get_users_list(
    users_service: FromDishka[UsersService],
    admin: FromDishka[AdminUserSchema],
    filters: UserFiltersDep,
    paginator: PaginatorDep,
) -> PaginatedSchema[UserResponseSchema]:
    return await users_service.get_list(filters=filters, paginator=paginator)


@router.post(
    "/users/{user_id}/block",
    summary="Блокировка пользователя (только админ)",
    dependencies=[Depends(bearer_scheme)],
)
@inject
async def block_user(
    user_id: UUID,
    users_service: FromDishka[UsersService],
    auth_service: FromDishka[AuthService],
    admin: FromDishka[AdminUserSchema],
) -> UserResponseSchema:
    """Заблокированный пользователь не может войти и пользоваться API."""
    blocked = await users_service.block(pk=user_id)
    await auth_service.revoke_user_session(user_id=user_id)
    return blocked


@router.post(
    "/users/{user_id}/unblock",
    summary="Разблокировка пользователя (только админ)",
    dependencies=[Depends(bearer_scheme)],
)
@inject
async def unblock_user(
    user_id: UUID,
    users_service: FromDishka[UsersService],
    admin: FromDishka[AdminUserSchema],
) -> UserResponseSchema:
    return await users_service.unblock(pk=user_id)
