#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimAtmosphereProfile.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "MurimCrossingsValidator.h"
#include "Tests/MurimCityDataScope.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags CrossingsTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

/** The research plan asks for no indirect boost, no leak and only light local compression. */
constexpr float MaxSkyIndirect = 1.0f;
constexpr float MinLocalShadow = 0.6f;
constexpr double BeaconDistanceCm = 25322.0;
constexpr double NearExchangeCm = 600.0;
constexpr float MaxBeaconFogOpacity = 0.60f;

/** Loads the shipped map into its own game world and tears it down again. */
struct FScopedCrossingsWorld
{
	UGameInstance* GameInstance = nullptr;
	UWorld* World = nullptr;
	UWorld* PreviousGWorld = nullptr;
	bool bPreviousPlayInEditorWorld = false;
	FString Error;

	bool Load()
	{
		PreviousGWorld = GWorld;
		bPreviousPlayInEditorWorld = GIsPlayInEditorWorld;
		GameInstance = NewObject<UGameInstance>(GEngine);
		GameInstance->AddToRoot();
		GameInstance->InitializeStandalone(TEXT("T_ENG_34_Standalone"));
		FWorldContext* const Context = GameInstance->GetWorldContext();
		if (FindPackage(nullptr, MurimAssetPaths::CrossingsMap) != nullptr)
		{
			Context->PIEInstance = 9;
#if WITH_EDITOR
			if (GIsEditor && !IsRunningGame())
			{
				Context->WorldType = EWorldType::PIE;
			}
#endif
		}
		const FDelegateHandle Handle = FWorldDelegates::OnWorldInitializedActors.AddLambda(
		    [Context](const UWorld::FActorsInitializedParams& Params)
		    {
			    if (Params.World && Params.World == Context->World() && !Params.World->GetFirstPlayerController())
			    {
				    Params.World->SpawnActor<AMurimPlayerController>();
			    }
		    });
		const bool bLoaded =
		    GEngine->LoadMap(*Context, FURL(nullptr, MurimAssetPaths::CrossingsMap, TRAVEL_Absolute), nullptr, Error);
		FWorldDelegates::OnWorldInitializedActors.Remove(Handle);
		World = bLoaded ? Context->World() : nullptr;
		return World != nullptr;
	}

	~FScopedCrossingsWorld()
	{
		if (World)
		{
			World->EndPlay(EEndPlayReason::Quit);
			GameInstance->Shutdown();
			World->RemoveFromRoot();
			World->DestroyWorld(false);
			GEngine->DestroyWorldContext(World);
		}
		if (GameInstance)
		{
			GameInstance->RemoveFromRoot();
		}
		if (PreviousGWorld)
		{
			GWorld = PreviousGWorld;
		}
		GIsPlayInEditorWorld = bPreviousPlayInEditorWorld;
	}
};

void ReportWarnings(FAutomationTestBase& Test, const TCHAR* Label, const FMurimConfigValidationResult& Result)
{
	constexpr int32 MaxReported = 12;
	for (int32 Idx = 0; Idx < FMath::Min(Result.Warnings.Num(), MaxReported); ++Idx)
	{
		Test.AddError(FString::Printf(TEXT("%s: %s"), Label, *Result.Warnings[Idx]));
	}
	Test.TestTrue(FString::Printf(TEXT("%s valid (%d faults)"), Label, Result.Warnings.Num()), Result.bValid);
}

TArray<FMurimCrossingsDoor> ToCoreDoors(const TArray<FMurimDoorInstanceSpec>& Specs)
{
	TArray<FMurimCrossingsDoor> Doors;
	Doors.Reserve(Specs.Num());
	for (const FMurimDoorInstanceSpec& Spec : Specs)
	{
		Doors.Add(FMurimCrossingsDoor{Spec.DoorId, Spec.BuildingId, Spec.LocationCm.X, Spec.LocationCm.Y,
		                              Spec.LocationCm.Z, Spec.ClearOpeningCm});
	}
	return Doors;
}

/** Straight ray at constant height through the analytic fog, ignoring its height falloff: an upper bound. */
float FogOpacityAt(const FMurimAirState& Air, double DistanceCm)
{
	const double Path = FMath::Max(0.0, DistanceCm - Air.FogStartCm);
	return FMath::Min(Air.FogMaxOpacity, static_cast<float>(1.0 - FMath::Exp(-Air.FogDensity * 0.001 * Path)));
}

// T-ENG-35 checks capture metadata and T-ART-13 audits the recorded controls. Verify the corresponding
// material and point light in the loaded hall so a correct sidecar alone cannot mask a disconnected lamp.
void CheckHallLampControls(FAutomationTestBase& Test, UMurimTimeWeatherSubsystem& Weather)
{
	const auto* Lamp = Cast<UPointLightComponent>(Weather.FindUrbanLightAt(FVector(8940, -980, 1300)));
	if (!Test.TestNotNull(TEXT("SJ-04 has the southern hall point light"), Lamp))
	{
		return;
	}
	Test.TestTrue(TEXT("The hall point light uses lumens"), Lamp->GetLightUnits() == ELightUnits::Lumens);
	const auto Check = [&Test, &Weather, Lamp](const TCHAR* Phase, float Schedule, float Emission, float Spill)
	{
		constexpr float HallLumens = 260.0f * 0.24f; // D4-02 room lamp and the assembly calibration.
		Test.TestEqual(FString::Printf(TEXT("%s preserves the simulated schedule"), Phase),
		               Weather.GetEnvironmentSnapshot().UrbanLightWeight, static_cast<double>(Schedule));
		Test.TestEqual(FString::Printf(TEXT("%s preserves the scheduled MPC input"), Phase),
		               Weather.GetMpcParameterSnapshot().UrbanLightWeight, Schedule);
		float AppliedEmission = -1.0f, AppliedSpill = -1.0f;
		Test.TestTrue(FString::Printf(TEXT("%s reads the material and spill weights"), Phase),
		              Weather.ReadLampTestWeights(AppliedEmission, AppliedSpill));
		Test.TestEqual(FString::Printf(TEXT("%s paper emission"), Phase), AppliedEmission, Emission);
		Test.TestEqual(FString::Printf(TEXT("%s spill weight"), Phase), AppliedSpill, Spill);
		Test.TestEqual(FString::Printf(TEXT("%s hall light visibility"), Phase), Lamp->IsVisible(), Spill > 0.0f);
		Test.TestEqual(FString::Printf(TEXT("%s hall light lumens"), Phase), Lamp->Intensity, HallLumens * Spill,
		               0.01f);
	};

	Weather.ForceWeather(EMurimWeatherState::Clear, true);
	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600); // Noon
	Check(TEXT("Clear noon"), 0.0f, 0.0f, 0.0f);
	Weather.SetLampTestWeights(1.0f, 1.0f);
	Check(TEXT("Forced noon"), 0.0f, 1.0f, 1.0f);
	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 33300); // 18:30, halfway through ignition
	Check(TEXT("Forced dusk"), 0.5f, 1.0f, 1.0f);
	Weather.SetLampTestWeights({}, {});
	Check(TEXT("Restored at dusk"), 0.5f, 0.5f, 0.5f);
	Weather.SetLampTestWeights(0.0f, {});
	Check(TEXT("Emission off"), 0.5f, 0.0f, 0.5f);
	Weather.SetLampTestWeights({}, 0.0f);
	Check(TEXT("Spill off"), 0.5f, 0.5f, 0.0f);
	Weather.SetLampTestWeights({}, {});
	Check(TEXT("Controls cleared"), 0.5f, 0.5f, 0.5f);
}
} // namespace

// T-ENG-32: the shipped city data agrees with the survey.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsDataTest, "MurimGame.Crossings.T_ENG_32_CityDataMatchesTheDrawing",
                                 CrossingsTestFlags)
bool FMurimCrossingsDataTest::RunTest(const FString& Parameters)
{
	const FMurimScopedCityData City(EMurimCityData::Crossings);
	FMurimShuangjinBoundsConfig Bounds;
	FMurimGhostCameraConfig Camera;
	FMurimDistrictsConfig Districts;
	TestTrue(TEXT("Bounds load"), UMurimConfigFileLoader::LoadShuangjinBoundsConfig(Bounds));
	TestTrue(TEXT("Camera loads"), UMurimConfigFileLoader::LoadGhostCameraConfig(Camera));
	TestTrue(TEXT("Districts load"), UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(Districts));
	for (const FMurimVec3& Point : {Camera.HomePosCm, Camera.TitleDriftStartPosCm, Camera.TitleDriftEndPosCm})
	{
		TestTrue(TEXT("Home and title views stay in the playable box"),
		         Point.X >= Bounds.PlayableMinXCm && Point.X <= Bounds.PlayableMaxXCm &&
		             Point.Y >= Bounds.PlayableMinYCm && Point.Y <= Bounds.PlayableMaxYCm &&
		             Point.Z >= Bounds.MinWaterClearanceCm && Point.Z <= Bounds.SkyCeilingZCm);
	}

	TArray<FMurimCrossingsLot> Lots;
	TestTrue(TEXT("Lots load"), UMurimConfigFileLoader::LoadCrossingsLots(Lots));
	ReportWarnings(*this, TEXT("Lots"), MurimCrossingsValidator::ValidateLots(Lots));
	const FMurimDistrictModel Model(Districts);
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		if (Model.ResolveDistrictStateless(Lot.CenterXCm, Lot.CenterYCm) != Lot.District)
		{
			AddError(FString::Printf(TEXT("The compass names the wrong district at %s"), *Lot.Id));
		}
	}

	TArray<FMurimBuildingShelterSpec> Shelters;
	FVector4f ShelterBounds;
	TestTrue(TEXT("Cover loads"), UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(Shelters, ShelterBounds));
	TArray<FMurimCoverBox> Cover;
	for (const FMurimBuildingShelterSpec& Spec : Shelters)
	{
		Cover.Add(FMurimCoverBox{Spec.MinXCm, Spec.MinYCm, Spec.FloorZCm, Spec.MaxXCm, Spec.MaxYCm, Spec.RoofZCm});
	}
	ReportWarnings(*this, TEXT("Cover"), MurimCrossingsValidator::ValidateCover(Lots, Cover));

	TArray<FMurimAirLinkSpec> AirLinks;
	TestTrue(TEXT("Camera recovery paths load"), UMurimConfigFileLoader::LoadShuangjinAirLinks(AirLinks));
	TestEqual(TEXT("One recovery path per lot"), AirLinks.Num(), FMurimCrossingsCensus::Lots);

	TArray<FMurimDoorInstanceSpec> DoorSpecs;
	TestTrue(TEXT("Doors load"), UMurimConfigFileLoader::LoadShuangjinDoorsConfig(DoorSpecs));
	TArray<FString> Closed;
	ReportWarnings(*this, TEXT("Doors"), MurimCrossingsValidator::ValidateDoors(Lots, ToCoreDoors(DoorSpecs), Closed));
	if (!Closed.IsEmpty())
	{
		AddError(FString::Printf(TEXT("%d of %d lots have no entrance of 1.6 m or more, first %s"), Closed.Num(),
		                         Lots.Num(), *Closed[0]));
	}
	return true;
}

// T-ENG-33: the atmosphere profile loads, blends and rejects bad files whole.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsAtmosphereTest,
                                 "MurimGame.Crossings.T_ENG_33_AtmosphereProfileNeutralAndBlended", CrossingsTestFlags)
bool FMurimCrossingsAtmosphereTest::RunTest(const FString& Parameters)
{
	using FProfile = FMurimAtmosphereProfile;
	const FMurimScopedCityData City(EMurimCityData::Crossings);
	FProfile Profile;
	FString Error;
	const FString Path = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::Atmosphere);
	if (!TestTrue(TEXT("The shipped profile loads"), FProfile::LoadFromFile(Path, Profile, Error)))
	{
		AddError(Error);
		return false;
	}
	for (int32 Phase = 0; Phase < FProfile::PhaseCount; ++Phase)
	{
		for (int32 Weather = 0; Weather < FProfile::WeatherCount; ++Weather)
		{
			const FMurimAirState& Air = Profile.States[Phase][Weather];
			const FString Label = FString::Printf(TEXT("state %d.%d"), Phase, Weather);
			TestEqual(*(Label + TEXT(" has no skylight leak")), Air.SkyLeak, 0.0f);
			TestTrue(*(Label + TEXT(" has no indirect boost")), Air.SkyIndirect <= MaxSkyIndirect);
			TestTrue(*(Label + TEXT(" keeps local contrast")), Air.LocalShadow >= MinLocalShadow);
			TestTrue(*(Label + TEXT(" keeps the first exchange clear")), FogOpacityAt(Air, NearExchangeCm) < 0.01f);
			TestTrue(*(Label + TEXT(" fades with distance")),
			         FogOpacityAt(Air, BeaconDistanceCm) > FogOpacityAt(Air, 0.25 * BeaconDistanceCm));
		}
	}
	const int32 Rain = static_cast<int32>(FProfile::EWeather::Rain);
	for (int32 Phase = 0; Phase < FProfile::PhaseCount; ++Phase)
	{
		TestTrue(TEXT("The beacon at 253 m survives rain"),
		         FogOpacityAt(Profile.States[Phase][Rain], BeaconDistanceCm) <= MaxBeaconFogOpacity);
	}

	FMurimMpcParameterSnapshot Mpc;
	Mpc.CloudCoverage = 0.15f;
	Mpc.RainIntensity = 0.0f;
	Mpc.SnowIntensity = 0.0f;
	const FMurimPhaseWeights Noon{1.0f, 0.0f, 0.0f, 0.0f};
	TestEqual(TEXT("Pure noon returns the authored sun"), Profile.Evaluate(Noon, Mpc).SunLux,
	          Profile.States[0][0].SunLux, 1e-4f);
	Mpc.RainIntensity = 0.5f;
	Mpc.CloudCoverage = 1.0f;
	TestEqual(TEXT("Half rain is halfway from cloud to rain"), Profile.Evaluate(Noon, Mpc).FogDensity,
	          0.5f * (Profile.States[0][1].FogDensity + Profile.States[0][Rain].FogDensity), 1e-5f);

	const FString Scratch = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), TEXT("BadAtmosphere.json"));
	const TCHAR* const BadFiles[] = {TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"sunLuxx\":4}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"noon\":{\"sunLux\":4}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"sunLux\":900}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"evMin\":3,\"evMax\":1}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"morning\":[0.4,0.3],\"states\":{\"base\":{}}}"),
	                                 TEXT("{\"schemaVersion\":2,\"states\":{\"base\":{}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"rain\":3}}"),
	                                 TEXT("{\"schemaVersion\":1,\"morning\":0.3,\"states\":{\"base\":{}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"mornings\":[0.3,0.4],\"states\":{\"base\":{}}}"),
	                                 TEXT("{\"schemaVersion\":1,\"states\":{}}")};
	// Every faulty file below differs from this one by a single mistake.
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{}}}"), *Scratch);
	TestTrue(TEXT("The smallest valid profile loads"), FProfile::LoadFromFile(Scratch, Profile, Error));
	for (const TCHAR* Text : BadFiles)
	{
		FFileHelper::SaveStringToFile(Text, *Scratch);
		TestFalse(TEXT("A faulty profile is rejected whole"), FProfile::LoadFromFile(Scratch, Profile, Error));
		TestFalse(TEXT("A rejected profile stays inactive"), Profile.bActive);
	}
	IFileManager::Get().Delete(*Scratch);
	return true;
}

// Low has no Lumen. The authored ground colour has to replace the sky below the horizon, on every preset.
static void CheckLowSkyLight(FAutomationTestBase& Test, UWorld& World, UMurimTimeWeatherSubsystem& Weather)
{
	const USkyLightComponent* Sky = nullptr;
	for (TActorIterator<AActor> It(&World); It && !Sky; ++It)
	{
		Sky = It->FindComponentByClass<USkyLightComponent>();
	}
	IConsoleVariable* const Lumen = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	IConsoleVariable* const Cone = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AOSpecularOcclusionMode"));
	if (!Test.TestNotNull(TEXT("One sky light"), Sky) || !Test.TestNotNull(TEXT("Lumen switch"), Lumen) ||
	    !Test.TestNotNull(TEXT("Specular occlusion switch"), Cone))
	{
		return;
	}
	const int32 EngineCone = Cone->GetInt();
	for (const bool bLow : {true, false})
	{
		Lumen->Set(bLow ? 0 : 1, ECVF_SetByCode);
		Weather.ForceWeather(EMurimWeatherState::Clear, true);
		Test.TestTrue(TEXT("No sky shines up from below the horizon"), static_cast<bool>(Sky->bLowerHemisphereIsBlack));
		// GetMax() counts alpha, which is 1 for opaque black, so compare the colour channels only.
		const FLinearColor Bounce = Sky->LowerHemisphereColor;
		Test.TestEqual(TEXT("Only Low adds ground bounce"), FMath::Max3(Bounce.R, Bounce.G, Bounce.B) > 0.0f, bLow);
		Test.TestEqual(TEXT("Only Low replaces the specular cone test"), Cone->GetInt(), bLow ? 0 : EngineCone);
	}
	Lumen->Unset(ECVF_SetByCode);
}

// The title screen does not tick. Leaving a session from inside a room must not leave the room's exposure on it.
static void CheckTitleAfterRoom(FAutomationTestBase& Test, AMurimGameMode& Mode, UMurimTimeWeatherSubsystem& Weather,
                                const APostProcessVolume* Grade)
{
	AMurimGhostCamera* const Camera = Mode.GetGhostCamera();
	TArray<FMurimCrossingsLot> Lots;
	UMurimConfigFileLoader::LoadCrossingsLots(Lots);
	if (!Test.TestTrue(TEXT("Camera, grade and lots for the title check"), Camera && Grade && !Lots.IsEmpty()))
	{
		return;
	}
	Weather.EnterTitleScreen();
	const float TitleBias = Grade->Settings.AutoExposureBias;
	const float TitleFloor = Grade->Settings.AutoExposureMinBrightness;
	Mode.StartNewSession();
	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600);
	const float StreetBias = Grade->Settings.AutoExposureBias;
	Camera->SetCameraPoseForPlaytest(Lots[0].CenterXCm, Lots[0].CenterYCm, Lots[0].FloorZCm + 160.0, 0.0, 0.0);
	for (int32 Step = 0; Step < 60; ++Step)
	{
		Weather.Tick(0.05f);
	}
	Test.TestTrue(TEXT("The eye adapts to the room first"), Grade->Settings.AutoExposureBias > StreetBias + 0.1f);
	Weather.EnterTitleScreen();
	Test.TestEqual(TEXT("The title drops the room's exposure bias"), Grade->Settings.AutoExposureBias, TitleBias, 1e-3f);
	Test.TestEqual(TEXT("The title drops the room's exposure floor"), Grade->Settings.AutoExposureMinBrightness, TitleFloor,
	               1e-3f);
}

// T-ENG-34: the assembled map binds its data, doors, lamps and air.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsMapTest, "MurimGame.Crossings.T_ENG_34_MapBindingsDoorsLightsAndAir",
                                 CrossingsTestFlags)
bool FMurimCrossingsMapTest::RunTest(const FString& Parameters)
{
	// Start from the wrong choice, so the map itself has to select its data.
	const FMurimScopedCityData City(EMurimCityData::InspectionCity);
	FScopedCrossingsWorld Map;
	if (!Map.Load())
	{
		AddError(FString::Printf(TEXT("L_ShuangjinCrossings did not load: %s"), *Map.Error));
		return false;
	}
	UMurimTimeWeatherSubsystem* const Weather = Map.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	UMurimDoorRegistrySubsystem* const Registry = Map.World->GetSubsystem<UMurimDoorRegistrySubsystem>();
	AMurimGameMode* const Mode = Map.World->GetAuthGameMode<AMurimGameMode>();
	if (!TestNotNull(TEXT("Clock and weather run"), Weather) || !TestNotNull(TEXT("Door registry runs"), Registry) ||
	    !TestNotNull(TEXT("Game mode runs"), Mode))
	{
		return false;
	}
	TestTrue(TEXT("The map selects its own data"),
	         UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings);
	TestTrue(TEXT("The city's atmosphere is active"), Weather->GetAtmosphereProfile().bActive);
	TestTrue(TEXT("The shelter grid is complete"), Weather->CanActivateCityShelterGrid());

	TArray<FMurimDoorInstanceSpec> Specs;
	UMurimConfigFileLoader::LoadShuangjinDoorsConfig(Specs);
	TestTrue(TEXT("The city has doors"), !Specs.IsEmpty());
	TestEqual(TEXT("Every door in the data is registered"), Registry->GetDoorCount(), Specs.Num());
	for (const FMurimDoorInstanceSpec& Spec : Specs)
	{
		const AMurimDoorActor* const Door = Registry->FindDoorById(Spec.DoorId);
		if (!Door)
		{
			AddError(FString::Printf(TEXT("Door %s is missing from the map"), *Spec.DoorId));
		}
		else if (Door->GetDoorVariant() != Spec.Variant || !Door->GetPrimaryLeafMesh()->GetStaticMesh())
		{
			AddError(FString::Printf(TEXT("Door %s has the wrong variant or no leaf"), *Spec.DoorId));
		}
	}

	int32 Pockets = 0, Practical = 0, Shadowed = 0, Batches = 0;
	const APostProcessVolume* Grade = nullptr;
	const ULocalFogVolumeComponent* Pocket = nullptr;
	for (TActorIterator<AActor> It(Map.World); It; ++It)
	{
		if (const APostProcessVolume* Volume = Cast<APostProcessVolume>(*It))
		{
			Grade = Volume;
		}
		if (It->ActorHasTag(MurimSceneTags::LocalFog))
		{
			++Pockets;
			Pocket = It->FindComponentByClass<ULocalFogVolumeComponent>();
			TestTrue(TEXT("Fog pockets scale evenly"), It->GetActorScale3D().AllComponentsEqual(1e-3));
		}
		if (It->ActorHasTag(MurimSceneTags::UrbanLight))
		{
			++Practical;
			const ULightComponent* const Light = It->FindComponentByClass<ULightComponent>();
			Shadowed += Light && Light->CastShadows ? 1 : 0;
		}
		if (const UInstancedStaticMeshComponent* Batch = It->FindComponentByClass<UInstancedStaticMeshComponent>())
		{
			if (It->FindComponentByClass<UStaticMeshComponent>() == Batch)
			{
				++Batches;
				TestTrue(*FString::Printf(TEXT("%s has a mesh and instances"), *It->GetName()),
				         Batch->GetStaticMesh() != nullptr && Batch->GetInstanceCount() > 0);
			}
		}
	}
	TestTrue(TEXT("The city is built"), Batches > 100);
	TestTrue(TEXT("Mist pockets are placed"), Pockets >= 4);
	TestTrue(TEXT("Practical lights are placed"), Practical > 0);
	TestTrue(TEXT("At most 32 practical lights cast shadows"),
	         Weather->GetShadowCastingUrbanLightCount() <= MurimConfigLimits::MaxShadowCastingUrbanLights &&
	             Shadowed <= MurimConfigLimits::MaxShadowCastingUrbanLights);

	Mode->StartNewSession();
	Weather->ForceClockState(1, EMurimSeason::Spring, 3, 13050); // 07:15
	Weather->ForceWeather(EMurimWeatherState::Clear, true);
	if (TestNotNull(TEXT("One grade volume"), Grade))
	{
		TestEqual(TEXT("No skylight leak reaches the view"), Grade->Settings.LumenSkylightLeaking, 0.0f);
		TestEqual(TEXT("No indirect multiplier reaches the view"), Grade->Settings.IndirectLightingIntensity, 1.0f);
		TestEqual(TEXT("No diffuse boost reaches the view"), Grade->Settings.LumenDiffuseColorBoost, 1.0f);
	}
	if (AMurimGhostCamera* const Camera = Mode->GetGhostCamera(); Pocket && Camera)
	{
		const float DawnMist = Pocket->HeightFogExtinction;
		TestTrue(TEXT("Dawn puts mist on the water"), DawnMist > 0.0f);
		TArray<FMurimCrossingsLot> Lots;
		UMurimConfigFileLoader::LoadCrossingsLots(Lots);
		if (TestTrue(TEXT("Lots load"), !Lots.IsEmpty()))
		{
			const FMurimCrossingsLot& Lot = Lots[0];
			Camera->SetCameraPoseForPlaytest(Lot.CenterXCm, Lot.CenterYCm, Lot.FloorZCm + 160.0, 0.0, 0.0);
			Weather->Tick(0.05f);
			TestTrue(TEXT("The camera is under a roof"), Weather->IsCameraSheltered());
			TestEqual(TEXT("Stepping indoors leaves the far mist alone"), Pocket->HeightFogExtinction, DawnMist, 1e-3f);
		}
		Weather->ForceClockState(1, EMurimSeason::Spring, 3, 21600); // noon
		TestTrue(TEXT("Clear noon burns the mist off"), Pocket->HeightFogExtinction < 0.01f);
	}
	Weather->ForceWeather(EMurimWeatherState::Clear, true);
	Weather->ForceWeather(EMurimWeatherState::Rain, false);
	Weather->AdvanceTimeTicks(900); // Halfway into the 1,800-tick spring weather transition.
	const auto& Shower = Weather->GetEnvironmentSnapshot();
	const auto& Surface = Weather->GetMpcParameterSnapshot();
	TestTrue(TEXT("Shower is underway before the ground saturates"),
	         Shower.RainIntensity > 0.05 && Shower.Wetness < 0.9 && Shower.PuddleFill < 0.75);
	TestEqual(TEXT("Wet joints follow simulated rain history"), Surface.Wetness, static_cast<float>(Shower.Wetness));
	TestEqual(TEXT("Basins do not prefill at storm onset"), Surface.PuddleFill, static_cast<float>(Shower.PuddleFill));
	Weather->ForceWeather(EMurimWeatherState::Rain, true);
	TestEqual(TEXT("Immediate rain is still a saturated diagnostic"), Surface.PuddleFill, 1.0f);
	Weather->ForceWeather(EMurimWeatherState::Clear, false);
	Weather->AdvanceTimeTicks(900);
	TestTrue(TEXT("The basin retains water as the rain eases"), Shower.PuddleFill > 0.0);
	TestEqual(TEXT("Clearing retains accumulated water"), Surface.PuddleFill, static_cast<float>(Shower.PuddleFill));
	Weather->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
	Weather->ForceWeather(EMurimWeatherState::Clear, true);
	Weather->ForceWeather(EMurimWeatherState::Snow, false);
	Weather->AdvanceTimeTicks(900);
	const auto& Snowfall = Weather->GetEnvironmentSnapshot();
	TestTrue(TEXT("Snow is falling before the ground is fully covered"),
	         Snowfall.SnowIntensity > 0.05 && Snowfall.SnowCover < 0.85);
	TestEqual(TEXT("Snow accumulates with the simulation"), Surface.SnowCover, static_cast<float>(Snowfall.SnowCover));
	Weather->ForceWeather(EMurimWeatherState::Snow, true);
	TestEqual(TEXT("Immediate snow is still a saturated diagnostic"), Surface.SnowCover, 1.0f);
	CheckHallLampControls(*this, *Weather);
	Weather->ForceClockState(1, EMurimSeason::Spring, 3, 21600);
	CheckLowSkyLight(*this, *Map.World, *Weather);
	CheckTitleAfterRoom(*this, *Mode, *Weather, Grade);
	return true;
}

#endif
