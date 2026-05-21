# Weather MCP Server

A local MCP (Model Context Protocol) server that wraps the free [Open-Meteo API](https://open-meteo.com/) to give AI agents real-time weather data and activity recommendations — no API key required.

## Overview

This server exposes weather data as MCP tools, making it available to any MCP-compatible AI client (Claude Desktop, etc.). It demonstrates how to wrap a real external API with proper error handling, geocoding, and domain logic — moving beyond basic CRUD into genuine data integration.

## Tech Stack

- **Python 3.14**
- **FastMCP** — MCP server framework
- **Requests** — HTTP client for API calls
- **Open-Meteo** — Free, no-auth weather API

## Features

### Tools

| Tool | Description |
|---|---|
| `get_current_weather` | Current conditions (temp, wind, humidity, conditions) for any city |
| `get_forecast` | Day-by-day forecast for up to 7 days |
| `check_activity_suitability` | Analyzes forecast and recommends whether conditions suit an activity (hiking, running, cycling, etc.) |

### Error Handling

- City not found → clean message instead of crash
- API timeout → graceful fallback with retry suggestion
- No network → clear connection error message
- All edge cases return plain English, never a stack trace

## Installation

```bash
git clone https://github.com/xXDefcon-1Xx/weather-mcp.git
cd weather-mcp
pip install fastmcp requests
python server.py
```

## Configuration

### Claude Desktop (standard install)

Add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "weather": {
      "command": "python",
      "args": ["C:\\path\\to\\weather-mcp\\server.py"]
    }
  }
}
```

### Claude Desktop (Windows Store version)

The Windows Store version uses a different config path:

`%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "weather": {
      "command": "C:\\Users\\YourName\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe",
      "args": ["C:\\Users\\YourName\\weather-mcp\\server.py"]
    }
  }
}
```

Restart Claude Desktop after editing the config.

## Usage

Once connected, just talk to Claude naturally:

```
"What's the weather like in Tokyo right now?"

"Give me a 5-day forecast for Austin, Texas"

"Is this weekend good for hiking in Denver?"

"Should I go cycling in Seattle today?"

"What are conditions like in asdfgh?"   ← returns a clean error, not a crash
```

## How It Works

### MCP Architecture

Each Python function decorated with `@mcp.tool()` is automatically exposed as an MCP tool with a generated JSON schema. Claude reads those schemas and decides when to call each tool based on the docstring and parameter descriptions.

```
Claude Desktop  →  MCP Protocol  →  server.py  →  Open-Meteo API
     ↑                                                    ↓
  Response  ←  formatted string  ←  parsed JSON  ←  weather data
```

### Geocoding Flow

City names are resolved to latitude/longitude using Open-Meteo's free geocoding API before any weather request:

```
"Denver"  →  geocoding API  →  (39.7392, -104.9903)  →  forecast API
```

### Activity Suitability Logic

Each activity has defined thresholds for temperature range, max wind speed, and precipitation tolerance. The server checks the next 3 days against those thresholds and returns a plain-English recommendation with a per-day breakdown.

### WMO Weather Codes

Open-Meteo returns numeric [WMO weather codes](https://open-meteo.com/en/docs) (e.g. `63` = moderate rain). The server maps all codes to human-readable descriptions so Claude can reason about them naturally.
