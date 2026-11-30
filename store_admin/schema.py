from drf_spectacular.extensions import OpenApiAuthenticationExtension


class AdminJWTProtection(OpenApiAuthenticationExtension):
    target_class = "store_admin.access.StoreAdminJWT"
    name = "storeAdminJwt"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT",
                "description": "JWT issued by /api/store-admin/login/ with the store_admin scope."}
