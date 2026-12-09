using UnrealBuildTool;

public class MurimEditor : ModuleRules
{
    public MurimEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine",
                "UnrealEd",
                "Landscape",
                "LandscapeEditor",
                "ImageWrapper",
                "Niagara",
                "NiagaraEditor",
                "MurimCore",
                "MurimGame"
            }
        );

        PrivateDependencyModuleNames.AddRange(
            new string[]
            {
                "Slate",
                "SlateCore",
                "InputCore",
                "NiagaraCore"
            }
        );
    }
}
