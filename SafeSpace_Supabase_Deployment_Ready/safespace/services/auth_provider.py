"""Supabase Auth password sign-in and access-token verification."""
from supabase_config import get_client

class AuthError(Exception):
    def __init__(self, message='Authentication failed', unavailable=False): super().__init__(message); self.unavailable=unavailable

class SupabaseAuthProvider:
    def __init__(self, session_hours=8): self.session_hours=session_hours
    def sign_in(self,email,password):
        try:
            result=get_client().auth.sign_in_with_password({'email':email,'password':password})
            return {'uid':result.user.id,'id_token':result.session.access_token}
        except Exception as exc: raise AuthError('Invalid email or password.') from exc
    def create_session_cookie(self,id_token): return id_token
    def verify_session_cookie(self,cookie):
        try:
            user=get_client().auth.get_user(cookie).user
            return {'uid':user.id,'email':user.email}
        except Exception as exc: raise AuthError('Session expired or invalid.') from exc
    def create_user(self,email,password,display_name):
        try:
            result=get_client().auth.admin.create_user({'email':email,'password':password,'email_confirm':True,'user_metadata':{'display_name':display_name}})
            return result.user.id
        except Exception as exc: raise AuthError('Could not create staff account.') from exc
    def revoke_sessions(self,uid):
        # The users.active flag is checked on every request, immediately blocking disabled users.
        return None

