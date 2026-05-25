from pyrogram import Client
import asyncio

async def generate_session():
    print("Pyrogram Session String Generator")
    print("-" * 30)
    api_id = input("Enter API_ID: ")
    api_hash = input("Enter API_HASH: ")
    
    async with Client(":memory:", api_id=int(api_id), api_hash=api_hash) as app:
        session_string = await app.export_session_string()
        print("\n" + "="*30)
        print("YOUR SESSION STRING:")
        print("="*30)
        print(f"\n{session_string}\n")
        print("="*30)
        print("Copy the string above and save it in your .env file as SESSION_STRING")

if __name__ == "__main__":
    asyncio.run(generate_session())
