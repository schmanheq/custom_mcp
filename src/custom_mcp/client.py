import asyncio
import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from custom_mcp.const import SYSTEM_PROMPT


def mcp_tools_to_gemini_declarations(mcp_tools) -> list[types.Tool]:
    declarations = []
    for tool in mcp_tools:
        # Convert MCP inputSchema into a Gemini FunctionDeclaration
        params_schema = tool.input_schema 
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters_json_schema=params_schema,
            )
        )
    return [types.Tool(function_declarations=declarations)]


def extract_mcp_text(call_result) -> str:
    parts = []
    for block in call_result.content:
        if hasattr(block, "text") and block.text is not None:
            parts.append(block.text)
    return "\n".join(parts) if parts else json.dumps(call_result.model_dump())



load_dotenv()

async def main(prompt:str):
    server_params = StdioServerParameters(
        # This specifies the command to create the server
        command="uv",
        args=["run", "python", "src/custom_mcp/server.py"],
    )
    llm = genai.Client(api_key=os.getenv("GOOGLE_GENAI_APIKEY"))
    async with(
        # 1. Host spawns server process & opens STDIO streams
        stdio_client(server_params) as (read_stream, write_stream),
        # 2. Create MCP ClientSession and run initialize handshake
        ClientSession(read_stream, write_stream) as session
    ):
            await session.initialize()
            listed_tools  = await session.list_tools()
            gemini_tools = mcp_tools_to_gemini_declarations(listed_tools.tools)

            config = types.GenerateContentConfig(
                tools=gemini_tools,
                system_instruction=SYSTEM_PROMPT
            )

            contents: list[types.Content] = [
                types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            ]

            # Multi-step tool loop (e.g., list courses -> list materials -> read markdown)
            for _ in range(40):
                response = await llm.aio.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=contents,
                    config=config,
                )

                candidate = response.candidates[0]
                contents.append(candidate.content)

                function_calls = [
                    part.function_call
                    for part in candidate.content.parts
                    if part.function_call is not None
                ]

                if not function_calls:
                    return response.text

                response_parts = []
                for fc in function_calls:
                    print(f"calling {fc.name}")
                    mcp_res = await session.call_tool(fc.name, arguments=dict(fc.args or {}))
                    output_text = extract_mcp_text(mcp_res)
                    response_parts.append(
                        types.Part.from_function_response(
                            name=fc.name,
                            response={"result": output_text},
                        )
                    )

                    contents.append(types.Content(role="user", parts=response_parts))

            print("Stopped after max tool steps.")
if __name__ == "__main__":
    prompt="""
        I am a Computer Science graduate student. Using the tools and access you have to this semester's materials across all my courses, locate only the lecture materials for Machine Learning 1 (exclude assignments, readings, or other courses).
        Please keep the Lecture-by-Lecture Summaries short at 1 to 2 sentences, focusing on the core parts. However, more importantly while summarizing you should connect the lectures together how they interact in a bigger picture.
        """
    #res = asyncio.run(main(prompt))

    