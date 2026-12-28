using UnrealBuildTool;

public class MurimCore : ModuleRules
{
    public MurimCore(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.NoPCHs;
        MinSourceFilesForUnityBuildOverride = 1;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;

        PublicDependencyModuleNames.AddRange(new string[] { "Core" });
    }
}
