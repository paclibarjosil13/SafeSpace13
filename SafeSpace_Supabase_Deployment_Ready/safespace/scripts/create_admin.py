"""Create the first SafeSpace admin using Supabase Auth.
Run: python scripts/create_admin.py --email admin@example.edu --name "School Admin"
"""
import argparse, getpass, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # loads .env for local setup
from supabase_config import get_client

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--email',required=True); ap.add_argument('--name',required=True); ap.add_argument('--role',default='admin',choices=['admin','guidance_staff']); a=ap.parse_args()
    pw=getpass.getpass('Password (min 10 chars): ')
    if len(pw)<10 or pw!=getpass.getpass('Repeat password: '): sys.exit('Passwords must match and be at least 10 characters.')
    client=get_client(); user=client.auth.admin.create_user({'email':a.email.strip().lower(),'password':pw,'email_confirm':True,'user_metadata':{'display_name':a.name}}).user
    client.table('users').insert({'id':user.id,'display_name':a.name,'email':a.email.strip().lower(),'role':a.role,'active':True}).execute()
    print(f'Created {a.role}: {a.email}')
if __name__=='__main__': main()
