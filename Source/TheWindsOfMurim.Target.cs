using UnrealBuildTool;
using System.Collections.Generic;

public class TheWindsOfMurimTarget : TargetRules
{
    public TheWindsOfMurimTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;
        bOverrideBuildEnvironment = true;
        bUseLoggingInShipping = false;
        bUseChecksInShipping = false;

        ExtraModuleNames.AddRange(new string[] { "MurimCore", "MurimGame" });
    }
}
