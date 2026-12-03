using UnrealBuildTool;
using System.Collections.Generic;

public class TheWindsOfMurimEditorTarget : TargetRules
{
	public TheWindsOfMurimEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		bWarningsAsErrors = true;
		ExtraModuleNames.AddRange(new string[] { "MurimCore", "MurimGame" });
	}
}
