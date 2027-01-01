"""Chat for the dashboard's playground, authenticated by the browser session.

The browser never holds an API key. Each user's playground requests are counted
against one key, so the usual rate limit and quota apply.
"""

from fastapi import APIRouter, Depends, Response

from api import auth, openai_routes
from api.openai_schemas import ChatCompletionRequest

router = APIRouter(prefix="/dashboard/playground", tags=["Playground"])


@router.post("/chat")
def chat(request: ChatCompletionRequest, response: Response, user=Depends(auth.current_user)):
    """Stream a completion for the signed-in user."""
    api_key = openai_routes.authorize_completion(response, auth.key_store.playground_key(user["id"]))
    return openai_routes.stream(request, api_key)
