using UnrealBuildTool;

public class TheWindsOfMurimCookEditorTarget : TheWindsOfMurimEditorTarget
{
    public TheWindsOfMurimCookEditorTarget(TargetInfo Target) : base(Target)
    {
        // Cook-only Editor target omits MurimGameTests (excluded via GameTargetDenyList in .uproject)
        // while inheriting identical MurimCore/MurimGame/MurimEditor compiler flags and UBA cache keys.
        ExtraModuleNames.Remove("MurimGameTests");
    }
}
