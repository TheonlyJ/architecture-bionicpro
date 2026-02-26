import clickhouse_connect
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt
import httpx
import json
app = FastAPI()

KEYCLOAK_SERVER = "http://keycloak:8080"
REALM = "reports-realm"
CLIENT_ID = "reports-api"

JWKS_URL = f"{KEYCLOAK_SERVER}/realms/{REALM}/protocol/openid-connect/certs"
ISSUER = f"http://localhost:8080/realms/{REALM}"


security = HTTPBearer()

async def get_public_key(token: str):
    async with httpx.AsyncClient() as client:
        jwks = await client.get(JWKS_URL)
        jwks = jwks.json()

    unverified_header = jwt.get_unverified_header(token)
    for key in jwks["keys"]:
        if key["kid"] == unverified_header["kid"]:
            return key

    raise HTTPException(status_code=401, detail="Invalid token header")

async def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    try:
        key = await get_public_key(token)

        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=ISSUER,
        )

        return payload
    except Exception as e:
        raise e
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )


origins = [
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"])

@app.get('/reports')
def get_reports(user=Depends(verify_token)):
    if 'prothetic_user' not in user['realm_access']['roles']:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,)
    print(user)
    username = user['preferred_username'].replace('prothetic','')
    client = clickhouse_connect.get_client(host='clickhouse', username='admin', password='admin')
    res = client.query("SELECT * FROM reports WHERE user = %s", username)
    fields = res.column_names
    rv = []
    for row in res.result_rows:
        line = dict(zip(fields, row))
        line['day'] = str(line['day'])
        rv.append(line)
    return Response(content=bytes(json.dumps(rv).encode('utf-8')), headers={'Content-Disposition': 'attachment; filename="reports.json"'},)
