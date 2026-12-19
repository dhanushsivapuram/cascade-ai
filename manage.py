import argparse
import getpass
import os
from enterprise import Store

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("role",choices=["analyst","approver"])
    args=parser.parse_args()
    password=getpass.getpass("Password (at least 12 characters): ")
    Store(os.environ.get("CASCADE_DB","enterprise.sqlite3")).register(args.username,password,args.role)
    print("Account created.")
