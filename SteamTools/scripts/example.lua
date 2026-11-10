-- Example Lua script for DLC/Depot data
-- This file demonstrates the format expected by MySteamManifestTool

local game = {
    appid = 730,
    name = "Counter-Strike 2",
    installdir = "Counter-Strike Global Offensive",
    depots = {
        [731] = "CS2 Shared Content",
        [732] = "CS2 Win Content",
    },
    dlcs = {
        -- No DLCs for this example
    }
}

return game
