using UnrealBuildTool;

public class MurimGameTests : ModuleRules
{
    public MurimGameTests(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivatePCHHeaderFile = "Private/MurimGameTestsPrivatePCH.h";
        bUseUnity = true;
        MinSourceFilesForUnityBuildOverride = 1;
        NumIncludedBytesPerUnityCPPOverride = 96 * 1024;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine",
                "InputCore",
                "EnhancedInput",
                "Slate",
                "SlateCore",
                "UMG",
                "Niagara",
                "MurimCore",
                "MurimGame"
            }
        );

        PrivateDependencyModuleNames.AddRange(
            new string[]
            {
                "Json",
                "JsonUtilities",
                "ApplicationCore",
                "RenderCore",
                "RHI"
            }
        );
    }
}
