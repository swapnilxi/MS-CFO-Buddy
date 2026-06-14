import os
import requests
from jose import jwt, JWTError
from fastapi import HTTPException, Request
from functools import lru_cache

COGNITO_REGION = os.getenv("COGNITO_REGION", "us-east-1")
COGNITO_USER_POOL_ID = os.getenv("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.getenv("COGNITO_CLIENT_ID", "")

JWKS_URL = f"https://cognito-idp.{COGNITO_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}/.well-known/jwks.json"
ISSUER = f"https://cognito-idp.{COGNITO_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}"


@lru_cache()
def get_jwks():
    """Fetch and cache the Cognito JWKS keys."""
    response = requests.get(JWKS_URL)
    response.raise_for_status()
    return response.json()["keys"]


def verify_cognito_token(token: str) -> dict:
    """Verify a Cognito JWT token and return its claims."""
    try:
        jwks = get_jwks()
        # Decode the header to find the correct key
        unverified_header = jwt.get_unverified_header(token)
        key = next(
            (k for k in jwks if k["kid"] == unverified_header["kid"]),
            None,
        )
        if not key:
            raise HTTPException(status_code=401, detail="Invalid token key")

        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=COGNITO_CLIENT_ID,
            issuer=ISSUER,
        )
        return claims
    except JWTError as e:
        raise HTTPException(status_code=401, detail=f"Token verification failed: {e}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Authentication failed: {e}")


async def require_auth(request: Request):
    """FastAPI dependency to enforce Cognito authentication conditionally."""
    use_cognito = os.getenv("USE_COGNITO_AUTH", "false").lower() == "true"
    
    if not use_cognito:
        # If Cognito is not enabled, bypass authentication
        return {"email": "local_dev@cfobuddy.com", "name": "Local Dev User"}

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    token = auth_header.split(" ", 1)[1]
    claims = verify_cognito_token(token)
    request.state.user = claims
    return claims
