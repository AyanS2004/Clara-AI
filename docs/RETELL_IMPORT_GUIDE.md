# Retell AI Manual Import Guide

Since Retell's free tier doesn't allow programmatic agent creation via API, this guide explains how to manually import the generated `agent_spec.json` into Retell's web UI.

## Prerequisites

1. Create a free Retell account at [https://www.retellai.com/](https://www.retellai.com/)
2. Have your generated `agent_spec.json` file ready

## Step-by-Step Import Process

### Step 1: Log into Retell Dashboard

1. Go to [https://app.retellai.com/](https://app.retellai.com/)
2. Sign in with your account

### Step 2: Create a New Agent

1. Click **"Create Agent"** or **"+ New Agent"** button
2. Select **"Create from scratch"** (not template)

### Step 3: Configure Basic Settings

From your `agent_spec.json`, copy these values:

#### Agent Name
```
Location in JSON: agent_name
Example: "Clara - ABC Fire Protection Services"
```
→ Paste into the **"Agent Name"** field

#### Voice Selection
```
Location in JSON: voice_style
```
→ Select a voice that matches the described style (e.g., "Professional" → choose a clear, neutral voice like "Rachel" or "Josh")

### Step 4: Configure the System Prompt (MOST IMPORTANT)

1. Find the **"System Prompt"** or **"Instructions"** section
2. Open your `agent_spec.json`
3. Copy the entire content of the `system_prompt` field
4. Paste it into Retell's system prompt text area

**Important:** The system prompt contains:
- Company-specific information
- Business hours and after-hours flows
- Emergency handling protocols
- Call transfer procedures
- Fallback protocols

### Step 5: Configure Variables (if supported)

If Retell supports custom variables, add these from `key_variables`:

| Variable | JSON Path | Example Value |
|----------|-----------|---------------|
| timezone | `key_variables.timezone` | "America/New_York" |
| business_hours_start | `key_variables.business_hours.start` | "8:00 AM" |
| business_hours_end | `key_variables.business_hours.end` | "5:00 PM" |
| address | `key_variables.address` | "123 Main St..." |

### Step 6: Configure Call Transfer (if supported)

From `call_transfer_protocol` in your JSON:

1. Enable call transfer functionality
2. Add phone numbers from `key_variables.emergency_routing.contacts`:
   - Primary contact phone
   - Backup contact phone
3. Set transfer timeout (typically 30 seconds)
4. Set retry count (typically 2)

### Step 7: Configure Fallback Behavior

From `fallback_protocol` in your JSON:

1. Set what happens when transfer fails
2. Configure voicemail or message-taking behavior
3. Set callback promise messaging

### Step 8: Save and Test

1. Click **"Save"** or **"Create Agent"**
2. Use Retell's test call feature to verify the agent
3. Test these scenarios:
   - Business hours greeting
   - After-hours greeting
   - Emergency call flow
   - Non-emergency call flow
   - Transfer failure handling

## Field Mapping Reference

| agent_spec.json Field | Retell UI Location |
|-----------------------|-------------------|
| `agent_name` | Agent Name |
| `voice_style` | Voice Selection |
| `system_prompt` | System Prompt / Instructions |
| `key_variables.timezone` | Custom Variables (if available) |
| `key_variables.business_hours` | Custom Variables or in System Prompt |
| `key_variables.emergency_routing` | Call Transfer Settings |
| `call_transfer_protocol` | Transfer Settings / System Prompt |
| `fallback_protocol` | Fallback Settings / System Prompt |

## Updating from V1 to V2

When you process an onboarding call and generate V2:

1. Open the existing agent in Retell
2. Review `changelog.md` to see what changed
3. Update only the changed fields:
   - If `system_prompt` changed → Update Instructions
   - If contacts changed → Update transfer numbers
   - If hours changed → Update variables/prompt
4. Save and re-test

## Troubleshooting

### Agent doesn't follow the prompt correctly
- Ensure you copied the ENTIRE system_prompt (it's long)
- Check for any truncation

### Call transfer not working
- Verify phone numbers are in correct format
- Check transfer timeout settings
- Test the destination numbers manually

### Agent mentions "function calls" or "tools"
- Review system prompt for any technical language
- The provided prompts are designed to avoid this

## Notes

- The `tool_invocation_placeholders` in agent_spec.json are for documentation only
- Retell handles tool calls internally - don't expose them to callers
- Test thoroughly before going live
