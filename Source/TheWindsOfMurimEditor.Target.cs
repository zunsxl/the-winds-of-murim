using UnrealBuildTool;
using System.Collections.Generic;

public class TheWindsOfMurimEditorTarget : TargetRules
{
    public TheWindsOfMurimEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;
        bOverrideBuildEnvironment = true;

        ExtraModuleNames.AddRange(new string[] { "MurimCore", "MurimGame", "MurimEditor" });
    }
}
