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

        if (Target.Platform == UnrealTargetPlatform.Win64)
        {
            // MSVC 14.52 emits C4864 in UE 5.8's Core/Public/Misc/Attribute.h; suppress only C4864 while keeping bWarningsAsErrors = true.
            AdditionalCompilerArguments = "/wd4864";
        }

        ExtraModuleNames.AddRange(new string[] { "MurimCore", "MurimGame" });
    }
}
