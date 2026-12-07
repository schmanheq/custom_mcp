import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server_params = StdioServerParameters(
        # This specifies the command to create the server
        command="uv",
        args=["run", "python", "src/custom_mcp/server.py"],
    )
    async with(
        # 1. Host spawns server process & opens STDIO streams
        stdio_client(server_params) as (read_stream, write_stream),
    
        # 2. Create MCP ClientSession and run initialize handshake
        ClientSession(read_stream, write_stream) as session
    ):
            await session.initialize()

            # 3. Discover available tools
            tools = await session.list_tools()
            print("Tools:", [t.name for t in tools.tools])

            # 4. Call add_numbers
            result = await session.call_tool("add_numbers", arguments={"a": 7, "b": 5})
            print("Result:", result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())