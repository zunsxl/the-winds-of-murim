#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Core/MurimAtmosphereProfile.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LevelStreaming.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "MurimGameModule.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceArrayFunctionLibrary.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "MurimCrossingsValidator.h"
#include "Scalability.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Tests/MurimCityDataScope.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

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

	bool Load(bool bFlushDetail = true)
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
		if (World && bFlushDetail)
		{
			AMurimGameMode::EnsureDetailSublevelLoaded(World);
		}
#if WITH_EDITOR
		if (World)
		{
			FStaticMeshCompilingManager::Get().FinishAllCompilation();
		}
#endif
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

const USpotLightComponent* FindWindowLight(UWorld& World)
{
	for (TActorIterator<AActor> It(&World); It; ++It)
	{
		if (It->ActorHasTag(MurimSceneTags::WindowLight))
		{
			return It->FindComponentByClass<USpotLightComponent>();
		}
	}
	return nullptr;
}

void CheckWindowLight(FAutomationTestBase& Test, UWorld& World, UMurimTimeWeatherSubsystem& Weather)
{
	const USpotLightComponent* const Window = FindWindowLight(World);
	if (!Test.TestNotNull(TEXT("Detail has a sky opening"), Window))
	{
		return;
	}
	Test.TestFalse(TEXT("Window spill is independent of lamps"), Window->GetOwner()->ActorHasTag(MurimSceneTags::UrbanLight));
	Test.TestTrue(TEXT("Cool window spill without a shadow slot"),
	              Window->bUseTemperature && Window->Temperature >= 8000.0f && !Window->CastShadows);

	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 40500);
	Weather.ForceWeather(EMurimWeatherState::Clear, true);
	const float Night = Window->Intensity;
	Test.TestTrue(TEXT("The window admits moonlight"), Window->IsVisible() && Night > 0.0f);
	Weather.SetLampTestWeights(0.0f, 0.0f);
	Test.TestTrue(TEXT("Moonlight survives the lamps going out"), Window->IsVisible() && Window->Intensity == Night);
	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600);
	Test.TestTrue(TEXT("The window admits daylight at noon"), Window->IsVisible());
	Test.TestEqual(TEXT("Clear noon is four times the night spill"), Window->Intensity, 4.0f * Night, 0.005f);
	Weather.SetLampTestWeights(1.0f, 1.0f);
	Test.TestEqual(TEXT("Forcing lamps leaves daylight intact"), Window->Intensity, 4.0f * Night, 0.005f);
	Weather.SetLampTestWeights({}, {});
	Weather.ForceWeather(EMurimWeatherState::Rain, true);
	Test.TestTrue(TEXT("Rain softens the noon patch"), Window->Intensity > Night && Window->Intensity < 4.0f * Night);
	Weather.ResolveWorldBindings();
	Weather.ForceClockState(1, EMurimSeason::Spring, 3, 40500);
	Test.TestEqual(TEXT("Rebinding at noon preserves the night pool"), Window->Intensity, Night, 0.005f);
	const ULightComponent* const Hall = Weather.FindUrbanLightAt(FVector(8940, -980, 1300));
	if (Test.TestNotNull(TEXT("Rebound the southern hall lamp"), Hall))
	{
		Test.TestEqual(TEXT("Hall returns to full output after a noon rebind"), Hall->Intensity, 62.4f, 0.005f);
		Test.TestTrue(TEXT("Hall recovers its shadow after a noon rebind"), Hall->IsVisible() && Hall->CastShadows);
	}
}

UNiagaraComponent* CheckBankRunoff(FAutomationTestBase& Test, UMurimTimeWeatherSubsystem& Weather)
{
	UNiagaraComponent* Bank = nullptr;
	int32 Replacements = 0, SharedSites = 0, Excluded = 0;
	const TArray<FVector> Expected = {{832, 6084.2, 824.7}, {1747.6, 4713.7, 884.6}, {2661.3, 3341.8, 940},
	                                {3574.7, 1969.8, 1006.1}, {4490.4, 599.3, 1063.7}};
	for (int32 I = 0; I < Weather.GetBoundLocalVfxCount(); ++I)
	{
		UNiagaraComponent* Comp = Weather.GetBoundLocalVfxComponent(I);
		if (!Comp || !Comp->GetAsset() || !Comp->GetOwner() ||
		    !Comp->GetOwner()->ActorHasTag(FName(TEXT("SJ_Drain"))))
		{
			continue;
		}
		const TArray<FVector> Sites = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
		    Comp, MurimNiagaraParams::SourceLocations);
		if (Comp->GetAsset()->GetPathName() == MurimAssetPaths::SJDrainVfx)
		{
			SharedSites += Sites.Num();
			for (const FVector& P : Sites)
			{
				if (P.Equals(FVector(-995, 8828.1, 750.6), .01) || P.Equals(FVector(-81.5, 7456.1, 790.5), .01))
				{
					++Excluded;
					Test.TestEqual(TEXT("The mixed quay batch stays together"), Sites.Num(), 14);
				}
			}
			continue;
		}
		Bank = Comp;
		++Replacements;
		Test.TestEqual(TEXT("Bank runoff asset"), Comp->GetAsset()->GetPathName(),
		               FString(MurimAssetPaths::CrossingsBankRunoff));
		const TArray<FVector> Bounds = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector(
		    Comp, MurimNiagaraParams::SourceExtents);
		if (Test.TestEqual(TEXT("Five bank outlets"), Sites.Num(), Expected.Num()) &&
		    Test.TestEqual(TEXT("Five outlet bounds"), Bounds.Num(), Expected.Num()))
		{
			for (int32 J = 0; J < Sites.Num(); ++J)
			{
				Test.TestTrue(TEXT("Outlet anchored in stone"), Sites[J].Equals(Expected[J], .01));
				Test.TestTrue(TEXT("Original containment"), Bounds[J].Equals(FVector(30.0), .01));
			}
		}
		const auto& Handles = Comp->GetAsset()->GetEmitterHandles();
		if (Test.TestEqual(TEXT("One emitter"), Handles.Num(), 1))
		{
			const auto* Data = Handles[0].GetEmitterData();
			Test.TestTrue(TEXT("Seeded world-space GPU runoff"), Data && Data->bDeterminism && !Data->bLocalSpace &&
			              Data->SimTarget == ENiagaraSimTarget::GPUComputeSim && Data->PreAllocationCount == 112);
			const auto* Sprite = Data && Data->GetRenderers().Num() == 1
			                         ? Cast<UNiagaraSpriteRendererProperties>(Data->GetRenderers()[0])
			                         : nullptr;
			Test.TestTrue(TEXT("Lit bank sprite follows velocity"),
			              Sprite && Sprite->Alignment == ENiagaraSpriteAlignment::VelocityAligned && Sprite->Material &&
			              Sprite->Material->GetPathName() == TEXT("/Game/VFX/Crossings/M_CityBankRunoff.M_CityBankRunoff"));
		}
	}
	Test.TestEqual(TEXT("Only the complete bank batch changes"), Replacements, 1);
	Test.TestEqual(TEXT("Remaining drain sites"), SharedSites, 40);
	Test.TestEqual(TEXT("Both bank sites among quay drains remain shared"), Excluded, 2);
	return Bank;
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
	const FMurimAirState Shower = Profile.Evaluate(Noon, Mpc);
	for (int32 Channel = 0; Channel < 3; ++Channel)
	{
		const FMurimAirState& Cloud = Profile.States[0][1];
		const FMurimAirState& Storm = Profile.States[0][Rain];
		TestEqual(TEXT("Shadow gain follows cloud cover and rain"), Shower.ShadowGain[Channel],
		          0.5f * (Cloud.ShadowGain[Channel] + Storm.ShadowGain[Channel]), 1e-5f);
		TestEqual(TEXT("Shadow lift follows cloud cover and rain"), Shower.ShadowLift[Channel],
		          0.5f * (Cloud.ShadowLift[Channel] + Storm.ShadowLift[Channel]), 1e-6f);
	}

	const FString Scratch = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), TEXT("BadAtmosphere.json"));
	const FString MissingPath =
	    FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), TEXT("MissingAtmosphere_T33.json"));
	IFileManager::Get().Delete(*MissingPath, false, true);
	TestFalse(TEXT("A missing profile file is rejected"), FProfile::LoadFromFile(MissingPath, Profile, Error));
	TestFalse(TEXT("A missing profile stays inactive"), Profile.bActive);
	TestFalse(TEXT("A missing profile populates error detail"), Error.IsEmpty());

	// Empty and oversized (> 64 KiB cap) files must be rejected whole.
	FFileHelper::SaveStringToFile(TEXT(""), *Scratch);
	TestFalse(TEXT("An empty profile file is rejected"), FProfile::LoadFromFile(Scratch, Profile, Error));
	TestFalse(TEXT("An empty profile stays inactive"), Profile.bActive);
	{
		FString Oversized = TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{}}}");
		Oversized.Reserve(static_cast<int32>(MurimConfigLimits::MaxJsonFileBytes) + 128);
		while (Oversized.Len() <= static_cast<int32>(MurimConfigLimits::MaxJsonFileBytes) + 64)
		{
			Oversized += TEXT("                                                                ");
		}
		FFileHelper::SaveStringToFile(Oversized, *Scratch);
		TestFalse(TEXT("An oversized profile file is rejected"), FProfile::LoadFromFile(Scratch, Profile, Error));
		TestFalse(TEXT("An oversized profile stays inactive"), Profile.bActive);
	}

	const TCHAR* const BadFiles[] = {
	    TEXT("{not valid json"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"sunLuxx\":4}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"noon\":{\"sunLux\":4}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"sunLux\":900}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"sunLux\":-0.001}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunSourceAngleDeg\":0.09}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"fogFalloff\":0.0005}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"fogSunExponent\":1.99}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"volumeDistanceCm\":2999}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"shadowGain\":[0.49,1,1]}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"shadowGain\":[1,1]}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"shadowGain\":[1,1,1,1]}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"shadowLift\":[0,0,0.020000001]}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunLux\":\"5\"}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunLux\":true}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunLux\":null}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunColor\":1.0}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"sunColor\":[1,\"bad\",1]}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"day\":{\"evMin\":3,\"evMax\":1}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.4,0.3],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.259,0.35],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.30,0.451],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.32,0.32],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.30],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[0.28,0.34,0.40],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":[\"bad\",0.34],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":2,\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{},\"rain\":3}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{\"base\":[]}}"),
	    TEXT("{\"schemaVersion\":1,\"morning\":0.3,\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"mornings\":[0.3,0.4],\"states\":{\"base\":{}}}"),
	    TEXT("{\"schemaVersion\":1,\"states\":{}}")};
	// Every faulty file below differs from this one by a single mistake.
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{}}}"), *Scratch);
	TestTrue(TEXT("The smallest valid profile loads"), FProfile::LoadFromFile(Scratch, Profile, Error));
	TestEqual(TEXT("Older profiles keep unit shadow gain"), Profile.States[0][0].ShadowGain[0], 1.0f);
	TestEqual(TEXT("Older profiles keep black at zero"), Profile.States[0][0].ShadowLift[1], 0.0f);
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"states\":{\"base\":{\"shadowLift\":[0,0.01,0.02]}}}"), *Scratch);
	TestTrue(TEXT("Shadow lift accepts both inclusive endpoints"), FProfile::LoadFromFile(Scratch, Profile, Error));
	TestEqual(TEXT("Maximum blue lift survives parsing"), Profile.States[0][0].ShadowLift[2], 0.02f);

	// Valid morning boundaries (0.26..0.45 inclusive) and interior values.
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"morning\":[0.26,0.45],\"states\":{\"base\":{}}}"),
	                              *Scratch);
	TestTrue(TEXT("Morning accepts exact inclusive bounds 0.26..0.45"), FProfile::LoadFromFile(Scratch, Profile, Error));
	TestEqual(TEXT("MorningStart parses 0.26"), Profile.MorningStart, 0.26f, 1e-6f);
	TestEqual(TEXT("MorningEnd parses 0.45"), Profile.MorningEnd, 0.45f, 1e-6f);
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"morning\":[0.30,0.38],\"states\":{\"base\":{}}}"),
	                              *Scratch);
	TestTrue(TEXT("Morning accepts interior bounds 0.30..0.38"), FProfile::LoadFromFile(Scratch, Profile, Error));
	TestEqual(TEXT("MorningStart parses 0.30"), Profile.MorningStart, 0.30f, 1e-6f);
	TestEqual(TEXT("MorningEnd parses 0.38"), Profile.MorningEnd, 0.38f, 1e-6f);

	// 4-tier override precedence: base < phase < weather < phase.weather, plus Evaluate blend/clamp edge cases.
	const TCHAR* const LayeredJson =
	    TEXT("{\"schemaVersion\":1,\"states\":{")
	    TEXT("\"base\":{\"sunLux\":10.0,\"fogDensity\":0.01,\"bloom\":0.2,\"saturation\":0.8},")
	    TEXT("\"dawn\":{\"sunLux\":6.0,\"fogDensity\":0.02,\"bloom\":0.4},")
	    TEXT("\"dusk\":{\"sunLux\":4.0},")
	    TEXT("\"night\":{\"sunLux\":0.0},")
	    TEXT("\"mist\":{\"fogDensity\":0.03,\"bloom\":0.5},")
	    TEXT("\"rain\":{\"fogDensity\":0.05,\"bloom\":0.6},")
	    TEXT("\"snow\":{\"fogDensity\":0.08,\"bloom\":0.7},")
	    TEXT("\"dawn.rain\":{\"bloom\":0.9}")
	    TEXT("}}");
	FFileHelper::SaveStringToFile(LayeredJson, *Scratch);
	FProfile Layered;
	TestTrue(TEXT("Layered 4-tier profile loads"), FProfile::LoadFromFile(Scratch, Layered, Error));
	const int32 DayIdx = static_cast<int32>(FProfile::EPhase::Day);
	const int32 DawnIdx = static_cast<int32>(FProfile::EPhase::Dawn);
	const int32 ClearIdx = static_cast<int32>(FProfile::EWeather::Clear);
	const int32 MistIdx = static_cast<int32>(FProfile::EWeather::Mist);
	const int32 SnowIdx = static_cast<int32>(FProfile::EWeather::Snow);
	TestEqual(TEXT("Tier 1 base applies to day.clear sunLux"), Layered.States[DayIdx][ClearIdx].SunLux, 10.0f, 1e-5f);
	TestEqual(TEXT("Tier 2 phase overrides base sunLux"), Layered.States[DawnIdx][ClearIdx].SunLux, 6.0f, 1e-5f);
	TestEqual(TEXT("Tier 2 phase overrides base bloom"), Layered.States[DawnIdx][ClearIdx].Bloom, 0.4f, 1e-5f);
	TestEqual(TEXT("Tier 3 weather overrides phase fogDensity"), Layered.States[DawnIdx][Rain].FogDensity, 0.05f, 1e-5f);
	TestEqual(TEXT("Tier 4 phase.weather overrides weather bloom"), Layered.States[DawnIdx][Rain].Bloom, 0.9f, 1e-5f);
	TestEqual(TEXT("Unoverridden base field survives all 4 tiers"), Layered.States[DawnIdx][Rain].Saturation, 0.8f,
	          1e-5f);

	// Evaluate: Rain + Snow > 1.0 normalization.
	{
		FMurimMpcParameterSnapshot BothFall;
		BothFall.CloudCoverage = 0.5f;
		BothFall.RainIntensity = 0.8f;
		BothFall.SnowIntensity = 0.8f;
		const FMurimAirState Norm = Layered.Evaluate(Noon, BothFall);
		TestEqual(TEXT("Rain+Snow>1 normalizes fogDensity to 50/50 Rain/Snow"), Norm.FogDensity,
		          0.5f * (Layered.States[DayIdx][Rain].FogDensity + Layered.States[DayIdx][SnowIdx].FogDensity), 1e-5f);
		TestEqual(TEXT("Rain+Snow>1 normalizes bloom to 50/50 Rain/Snow"), Norm.Bloom,
		          0.5f * (Layered.States[DayIdx][Rain].Bloom + Layered.States[DayIdx][SnowIdx].Bloom), 1e-5f);
	}
	// Evaluate: CloudCoverage, RainIntensity, and SnowIntensity clamping.
	{
		FMurimMpcParameterSnapshot LowClamp;
		LowClamp.CloudCoverage = -0.5f;
		LowClamp.RainIntensity = -0.3f;
		LowClamp.SnowIntensity = -0.2f;
		TestEqual(TEXT("Negative cloud/rain/snow clamp to pure Clear"), Layered.Evaluate(Noon, LowClamp).FogDensity,
		          Layered.States[DayIdx][ClearIdx].FogDensity, 1e-5f);
		FMurimMpcParameterSnapshot HighCloud;
		HighCloud.CloudCoverage = 1.5f;
		TestEqual(TEXT("CloudCoverage > 1 clamps to pure Mist"), Layered.Evaluate(Noon, HighCloud).FogDensity,
		          Layered.States[DayIdx][MistIdx].FogDensity, 1e-5f);
		FMurimMpcParameterSnapshot HighSnow;
		HighSnow.SnowIntensity = 2.0f;
		TestEqual(TEXT("SnowIntensity > 1 clamps to pure Snow"), Layered.Evaluate(Noon, HighSnow).FogDensity,
		          Layered.States[DayIdx][SnowIdx].FogDensity, 1e-5f);
		FMurimMpcParameterSnapshot MistSnow;
		MistSnow.CloudCoverage = 1.0f;
		MistSnow.SnowIntensity = 0.4f;
		TestEqual(TEXT("Partial snow with overcast blends Mist and Snow"), Layered.Evaluate(Noon, MistSnow).FogDensity,
		          0.6f * Layered.States[DayIdx][MistIdx].FogDensity + 0.4f * Layered.States[DayIdx][SnowIdx].FogDensity,
		          1e-5f);
	}
	// Evaluate: Zero phase weights and multi-phase + multi-weather blends.
	{
		const FMurimPhaseWeights ZeroPhase{0.0f, 0.0f, 0.0f, 0.0f};
		FMurimMpcParameterSnapshot Dry;
		const FMurimAirState ZeroAir = Layered.Evaluate(ZeroPhase, Dry);
		TestEqual(TEXT("Zero phase weights produce zero sunLux"), ZeroAir.SunLux, 0.0f, 1e-6f);
		TestEqual(TEXT("Zero phase weights produce zero fogDensity"), ZeroAir.FogDensity, 0.0f, 1e-6f);

		const FMurimPhaseWeights EqualPhases{0.25f, 0.25f, 0.25f, 0.25f};
		TestEqual(TEXT("Equal 4-phase Clear blend averages sunLux"), Layered.Evaluate(EqualPhases, Dry).SunLux,
		          0.25f * (10.0f + 6.0f + 4.0f + 0.0f), 1e-5f);

		const FMurimPhaseWeights DawnNight{0.0f, 0.4f, 0.0f, 0.6f};
		FMurimMpcParameterSnapshot Sleet;
		Sleet.RainIntensity = 0.5f;
		Sleet.SnowIntensity = 0.5f;
		const float ExpectedBloom = 0.4f * (0.5f * 0.9f + 0.5f * 0.7f) + 0.6f * (0.5f * 0.6f + 0.5f * 0.7f);
		TestEqual(TEXT("Multi-phase Rain+Snow blend computes exact weighted bloom"),
		          Layered.Evaluate(DawnNight, Sleet).Bloom, ExpectedBloom, 1e-5f);
	}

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

// A shed is a roof on posts: dry, but no room. A lit hall gives its lamps' light back on Low, where nothing traces it.
static void CheckShedsAndLampBounce(FAutomationTestBase& Test, AMurimGameMode& Mode, UMurimTimeWeatherSubsystem& Weather,
                                    UWorld& World, const APostProcessVolume* Grade)
{
	const USkyLightComponent* Sky = nullptr;
	for (TActorIterator<AActor> It(&World); It && !Sky; ++It)
	{
		Sky = It->FindComponentByClass<USkyLightComponent>();
	}
	AMurimGhostCamera* const Camera = Mode.GetGhostCamera();
	IConsoleVariable* const Lumen = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	TArray<FMurimCrossingsLot> Lots;
	UMurimConfigFileLoader::LoadCrossingsLots(Lots);
	const FMurimCrossingsLot* const Hall = Lots.FindByPredicate([](const FMurimCrossingsLot& L) { return L.Id == TEXT("D4-02"); });
	if (!Test.TestTrue(TEXT("Sky, camera, grade and hall for the room check"), Sky && Camera && Grade && Lumen && Hall))
	{
		return;
	}
	Mode.StartNewSession();
	auto Stand = [&](double X, double Y, double Z)
	{
		Camera->SetCameraPoseForPlaytest(X, Y, Z + 160.0, 0.0, 0.0);
		for (int32 Step = 0; Step < 80; ++Step)
		{
			Weather.Tick(0.05f);
		}
	};
	auto Bounce = [&]() { return FLinearColor(Sky->OcclusionTint).GetLuminance(); };
	// Out on the estuary, far from any house.
	constexpr double OpenX = -23000.0, OpenY = 3000.0, OpenZ = 100.0;
	for (const bool bLow : {true, false})
	{
		Lumen->Set(bLow ? 0 : 1, ECVF_SetByCode);
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 40500);
		Weather.ForceWeather(EMurimWeatherState::Clear, true);
		Stand(OpenX, OpenY, OpenZ);
		const FPostProcessSettings& Contact = Grade->Settings;
		Test.TestEqual(TEXT("Only Low overrides the contact radius"), !!Contact.bOverride_AmbientOcclusionRadius, bLow);
		Test.TestEqual(TEXT("Only Low overrides the radius units"), !!Contact.bOverride_AmbientOcclusionRadiusInWS, bLow);
		if (bLow)
		{
			Test.TestTrue(TEXT("Contact follows the surface in world space"), Contact.AmbientOcclusionRadiusInWS);
			Test.TestEqual(TEXT("The Low contact radius is 60 cm"), Contact.AmbientOcclusionRadius, 60.0f);
			Test.TestFalse(TEXT("Contact retains the preset intensity"), Contact.bOverride_AmbientOcclusionIntensity);
			Test.TestFalse(TEXT("Contact retains the preset bias"), Contact.bOverride_AmbientOcclusionBias);
		}
		const float StreetSky = Sky->Intensity;
		const float StreetBias = Grade->Settings.AutoExposureBias;
		Test.TestEqual(TEXT("The street gets no lamp bounce"), Bounce(), 0.0f, 1e-6f);
		int32 Sheds = 0;
		for (const FMurimCrossingsLot& Lot : Lots)
		{
			if (Lot.bOpenAir)
			{
				++Sheds;
				Stand(Lot.CenterXCm, Lot.CenterYCm, Lot.FloorZCm);
				Test.TestEqual(*(Lot.Id + TEXT(" keeps the street's sky light")), Sky->Intensity, StreetSky, 0.005f);
				Test.TestEqual(*(Lot.Id + TEXT(" keeps the street's exposure")), Grade->Settings.AutoExposureBias,
				               StreetBias, 1e-3f);
				Test.TestEqual(*(Lot.Id + TEXT(" gets no lamp bounce")), Bounce(), 0.0f, 1e-6f);
				// Shelter from the weather is another question than light. The falling rain and snow ask this grid.
				Test.TestTrue(*(Lot.Id + TEXT(" keeps rain and snow off")),
				              Weather.GetShelterGrid().IsPointSheltered(Lot.CenterXCm, Lot.CenterYCm, Lot.FloorZCm + 160.0));
				Test.TestTrue(*(Lot.Id + TEXT(" shelters the camera")), Weather.IsCameraSheltered());
			}
		}
		Test.TestTrue(TEXT("The city has open sheds"), Sheds > 0);
		Stand(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm);
		Test.TestEqual(TEXT("Only Low adds the hall's lamp bounce"), Bounce() > 1e-4f, bLow);
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600);
		Stand(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm);
		Test.TestEqual(TEXT("No bounce while the lamps are out"), Bounce(), 0.0f, 1e-6f);
		Stand(OpenX, OpenY, OpenZ);
		const float NoonSky = Sky->Intensity;
		const float NoonBias = Grade->Settings.AutoExposureBias;
		// Closed rooms keep their own light: Low dims the sky, and the eye opens on both presets. One house in each district.
		TSet<int32> Seen;
		for (const FMurimCrossingsLot& Lot : Lots)
		{
			if (Lot.bOpenAir || Seen.Contains(static_cast<int32>(Lot.District)))
			{
				continue;
			}
			Seen.Add(static_cast<int32>(Lot.District));
			Stand(Lot.CenterXCm, Lot.CenterYCm, Lot.FloorZCm);
			Test.TestEqual(*(Lot.Id + TEXT(" dims the sky only on Low")), Sky->Intensity < NoonSky * 0.6f, bLow);
			Test.TestTrue(*(Lot.Id + TEXT(" opens the eye")), Grade->Settings.AutoExposureBias > NoonBias + 0.3f);
			Test.TestTrue(*(Lot.Id + TEXT(" shelters the camera")), Weather.IsCameraSheltered());
		}
		Test.TestEqual(TEXT("A closed house in every district"), Seen.Num(), 6);
	}
	// Lamps keep their shadows, so nearby lit lamps refresh progressively after movement, never globally and never by day.
	IConsoleVariable* const Force =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.Virtual.Cache.ForceInvalidateLocal"));
	IConsoleVariable* const SunBias =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"));
	if (Test.TestTrue(TEXT("Shadow controls exist"), Force && SunBias))
	{
		auto RunLampTicks = [&](int32 Ticks, uint64& OutMaxPerTick, bool& bOutSawGlobalFlush)
		{
			const uint64 Start = Weather.GetLampShadowRefreshCount();
			OutMaxPerTick = 0;
			bOutSawGlobalFlush = false;
			for (int32 Step = 0; Step < Ticks; ++Step)
			{
				const uint64 Before = Weather.GetLampShadowRefreshCount();
				Weather.Tick(0.05f);
				OutMaxPerTick = FMath::Max(OutMaxPerTick, Weather.GetLampShadowRefreshCount() - Before);
				bOutSawGlobalFlush |= (Force->GetInt() != 0);
			}
			return Weather.GetLampShadowRefreshCount() - Start;
		};
		uint64 MaxPerTick = 0;
		bool bGlobalFlush = false;
		// Daytime noon: moving past lamps triggers zero lamp refreshes and never touches ForceInvalidateLocal.
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600);
		Camera->SetCameraPoseForPlaytest(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm + 160.0, 0.0, 0.0);
		RunLampTicks(40, MaxPerTick, bGlobalFlush);
		Camera->SetCameraPoseForPlaytest(Hall->CenterXCm + 600.0, Hall->CenterYCm, Hall->FloorZCm + 160.0, 0.0, 0.0);
		const uint64 DaytimeMove = RunLampTicks(120, MaxPerTick, bGlobalFlush);
		Test.TestEqual(TEXT("Noon movement triggers zero lamp shadow refreshes"), DaytimeMove, static_cast<uint64>(0));
		Test.TestFalse(TEXT("Noon never sets global ForceInvalidateLocal"), bGlobalFlush);
		// Nighttime: moving 600 cm refreshes nearby lit lamps progressively (<= 1 per tick), then stops while standing.
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 40500);
		TSet<const ULightComponent*> AuthoredShadowedLamps;
		for (TActorIterator<AActor> It(&World); It; ++It)
		{
			if (It->ActorHasTag(MurimSceneTags::UrbanLight))
			{
				if (const ULightComponent* const Lc = It->FindComponentByClass<ULightComponent>();
				    Lc && Lc->CastShadows)
				{
					AuthoredShadowedLamps.Add(Lc);
				}
			}
		}
		Camera->SetCameraPoseForPlaytest(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm + 160.0, 0.0, 0.0);
		RunLampTicks(200, MaxPerTick, bGlobalFlush);
		const IConsoleVariable* const LightScaleVar =
		    IConsoleManager::Get().FindConsoleVariable(TEXT("r.LightMaxDrawDistanceScale"));
		const double LightScale = LightScaleVar ? FMath::Max(0.1, static_cast<double>(LightScaleVar->GetFloat())) : 1.0;
		int32 ActiveNightShadowLamps = 0;
		int32 VisibleUnshadowedAuthored = 0;
		int32 DistantInRangeShadowLamps = 0;
		int32 CulledOffRangeUrbanLamps = 0;
		const FVector NightEye(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm + 160.0);
		for (TActorIterator<AActor> It(&World); It; ++It)
		{
			if (!It->ActorHasTag(MurimSceneTags::UrbanLight))
			{
				continue;
			}
			const ULightComponent* const Lc = It->FindComponentByClass<ULightComponent>();
			if (!Lc)
			{
				continue;
			}
			const double DistCm = FVector::Dist(Lc->GetComponentLocation(), NightEye);
			const double MaxDrawCm = static_cast<double>(Lc->MaxDrawDistance);
			const bool bAuthoredShadow = AuthoredShadowedLamps.Contains(Lc);
			if (bAuthoredShadow)
			{
				if (Lc->IsVisible() && !Lc->CastShadows)
				{
					++VisibleUnshadowedAuthored;
				}
				if (Lc->IsVisible() && Lc->CastShadows)
				{
					++ActiveNightShadowLamps;
					if (DistCm > 3600.0)
					{
						++DistantInRangeShadowLamps;
					}
				}
			}
			const ULocalLightComponent* const LocalLc = Cast<ULocalLightComponent>(Lc);
			const double RadiusCm = LocalLc ? static_cast<double>(LocalLc->AttenuationRadius) : 0.0;
			if (MaxDrawCm > 0.0 && MaxDrawCm < 50000.0 && DistCm > MaxDrawCm * LightScale + RadiusCm + 2600.0)
			{
				if (!Lc->IsVisible() && !Lc->CastShadows)
				{
					++CulledOffRangeUrbanLamps;
				}
			}
		}
		Test.TestEqual(TEXT("No visible authored shadowed urban lamp ever loses CastShadows (zero light leaks)"),
		               VisibleUnshadowedAuthored, 0);
		Test.TestTrue(TEXT("In-range authored shadowed urban lamps remain lit and shadowed"),
		              ActiveNightShadowLamps > 0 && ActiveNightShadowLamps <= Weather.GetShadowCastingUrbanLightCount());
		Test.TestTrue(TEXT("Distant (>36 m) in-range shadowed urban lamps (including Beacon) remain visible and shadowed"),
		              DistantInRangeShadowLamps > 0);
		Test.TestTrue(TEXT("Far off-draw-range urban lamps are completely culled (visibility + shadow off together)"),
		              CulledOffRangeUrbanLamps > 0);
		Camera->SetCameraPoseForPlaytest(Hall->CenterXCm + 600.0, Hall->CenterYCm, Hall->FloorZCm + 160.0, 0.0, 0.0);
		const uint64 NightMove = RunLampTicks(200, MaxPerTick, bGlobalFlush);
		Test.TestTrue(TEXT("Night movement refreshes nearby lit lamps progressively"), NightMove > 0);
		Test.TestTrue(TEXT("Per-tick lamp refresh batch is bounded <= 1"), MaxPerTick <= 1);
		Test.TestFalse(TEXT("Night refresh never sets global ForceInvalidateLocal"), bGlobalFlush);
		const uint64 Standing = RunLampTicks(120, MaxPerTick, bGlobalFlush);
		Test.TestEqual(TEXT("A standing eye costs no more refreshes"), Standing, static_cast<uint64>(0));
		Lumen->Set(0, ECVF_SetByCode);
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 21600);
		Stand(OpenX, OpenY, OpenZ);
		Test.TestTrue(TEXT("The street keeps the preset's sun shadow"), SunBias->GetFloat() > -0.4f);
		Stand(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm);
		Test.TestEqual(TEXT("A room on Low gets a sharper sun shadow"), SunBias->GetFloat(), -0.5f, 1e-3f);
		Weather.ForceClockState(1, EMurimSeason::Spring, 3, 40500);
		Stand(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm);
		Test.TestTrue(TEXT("Not at night"), SunBias->GetFloat() > -0.4f);
	}
	// Lamps come on as a glow and not in jumps.
	const UPointLightComponent* Lamp = nullptr;
	for (TActorIterator<AActor> It(&World); It && !Lamp; ++It)
	{
		if (It->ActorHasTag(MurimSceneTags::UrbanLight))
		{
			const UPointLightComponent* const Light = It->FindComponentByClass<UPointLightComponent>();
			Lamp = Light && Light->IsVisible() && Light->Intensity > 1.0f ? Light : nullptr;
		}
	}
	if (Test.TestNotNull(TEXT("A lamp burns at night"), Lamp))
	{
		const float Full = Lamp->Intensity;
		Weather.ForceClockState(1, EMurimSeason::Autumn, 3, 31500); // 17:30
		Weather.ForceWeather(EMurimWeatherState::Clear, true);
		float Last = 0.0f;
		float Worst = 0.0f;
		for (int32 Step = 0; Step < 3000; ++Step)
		{
			Weather.Tick(1.0f / 30.0f);
			if (Last > 0.02f * Full)
			{
				Worst = FMath::Max(Worst, FMath::Abs(Lamp->Intensity - Last) / Last);
			}
			Last = Lamp->Intensity;
		}
		Test.TestTrue(TEXT("The lamps come on during these minutes"), Last > 0.02f * Full);
		// One tick of the clock moves a lamp by about a percent here, and the drive adds up to another.
		Test.TestTrue(*FString::Printf(TEXT("No step in a lamp's light above 3 percent, worst %.3f"), Worst), Worst < 0.03f);
	}
	Lumen->Unset(ECVF_SetByCode);
}

// Keep the city's aligned translucency grid local to the Epic profile. Re-applying Epic writes the
// 48 px preset value again, even if the selected quality has not changed.
static void CheckTranslucencyGrid(FAutomationTestBase& Test, UMurimTimeWeatherSubsystem& Weather)
{
	IConsoleVariable* const Grid =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.TranslucencyVolume.GridPixelSize"));
	if (!Test.TestNotNull(TEXT("Translucency grid"), Grid))
	{
		return;
	}
	const Scalability::FQualityLevels Saved = Scalability::GetQualityLevels();
	auto SetTier = [&](int32 Tier)
	{
		Scalability::FQualityLevels Levels = Saved;
		Levels.GlobalIlluminationQuality = Tier;
		Scalability::SetQualityLevels(Levels, true);
		Weather.ForceWeather(EMurimWeatherState::Rain, true);
	};
	SetTier(3);
	Test.TestEqual(TEXT("Epic aligns the city grid"), Grid->GetInt(), 32);
	Test.TestTrue(TEXT("The city preserves the preset priority"),
	              (Grid->GetFlags() & ECVF_SetByMask) == ECVF_SetByScalability);
	SetTier(3);
	Test.TestEqual(TEXT("Reapplying Epic keeps the grid aligned"), Grid->GetInt(), 32);
	const FName ControlTag(TEXT("Murim.Crossings.VolumeControl"));
	Grid->Set(40, ECVF_SetByTemp, ControlTag);
	Weather.ForceWeather(EMurimWeatherState::Rain, true);
	Test.TestEqual(TEXT("An explicit grid control takes priority"), Grid->GetInt(), 40);
	SetTier(0);
	Grid->Unset(ECVF_SetByTemp, ControlTag);
	Test.TestEqual(TEXT("Low removes the city override under a control"), Grid->GetInt(), 48);
	Test.TestTrue(TEXT("Clearing a control restores the preset priority"),
	              (Grid->GetFlags() & ECVF_SetByMask) == ECVF_SetByScalability);
	SetTier(3);
	Test.TestEqual(TEXT("Epic after Low realigns the grid"), Grid->GetInt(), 32);
	SetTier(1);
	Test.TestEqual(TEXT("Medium keeps its own grid"), Grid->GetInt(), 128);
	SetTier(2);
	Test.TestEqual(TEXT("High keeps its own grid"), Grid->GetInt(), 64);
	SetTier(4);
	Test.TestEqual(TEXT("Cinematic keeps its own grid"), Grid->GetInt(), 32);
	SetTier(3);
	Scalability::SetQualityLevels(Saved, true);
	Weather.ForceWeather(EMurimWeatherState::Clear, true);
}

// T-ENG-34: the shadow settings of the city stop with it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsShadowsLeaveTest,
                                 "MurimGame.Crossings.T_ENG_34_ShadowSettingsEndWithTheCity", CrossingsTestFlags)
bool FMurimCrossingsShadowsLeaveTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Names[] = {TEXT("r.Shadow.Virtual.Cache.ForceInvalidateLocal"),
	                              TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"),
	                              TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectionalMoving"),
	                              TEXT("r.Shadow.Virtual.MaxPhysicalPages"), TEXT("r.DistanceFieldAO"),
	                              TEXT("r.Lumen.TranslucencyVolume.GridPixelSize")};
	auto Read = [&]()
	{
		TArray<float> Values;
		for (const TCHAR* Name : Names)
		{
			const IConsoleVariable* const Variable = IConsoleManager::Get().FindConsoleVariable(Name);
			Values.Add(Variable ? Variable->GetFloat() : UE_BIG_NUMBER);
		}
		return Values;
	};
	IConsoleVariable* const Lumen = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	if (!TestNotNull(TEXT("Lumen switch"), Lumen))
	{
		return false;
	}
	const TArray<float> Before = Read();
	{
		const FMurimScopedCityData City(EMurimCityData::Crossings);
		FScopedCrossingsWorld Map;
		if (!Map.Load())
		{
			AddError(FString::Printf(TEXT("L_ShuangjinCrossings did not load: %s"), *Map.Error));
			return false;
		}
		UMurimTimeWeatherSubsystem* const Weather = Map.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		AMurimGameMode* const Mode = Map.World->GetAuthGameMode<AMurimGameMode>();
		TArray<FMurimCrossingsLot> Lots;
		UMurimConfigFileLoader::LoadCrossingsLots(Lots);
		const FMurimCrossingsLot* const Hall =
		    Lots.FindByPredicate([](const FMurimCrossingsLot& L) { return L.Id == TEXT("D4-02"); });
		if (!TestTrue(TEXT("City, clock and hall"), Weather && Mode && Hall))
		{
			return false;
		}
		Mode->SetPlayMode(EMurimPlayMode::Inspection); // This test places the free camera itself
		Mode->StartNewSession();
		CheckTranslucencyGrid(*this, *Weather);
		Lumen->Set(0, ECVF_SetByCode);
		Weather->ForceClockState(1, EMurimSeason::Spring, 3, 21600);
		if (AMurimGhostCamera* const Camera = Mode->GetGhostCamera())
		{
			Camera->SetCameraPoseForPlaytest(Hall->CenterXCm, Hall->CenterYCm, Hall->FloorZCm + 160.0, 0.0, 0.0);
		}
		// Settle inside the Low-tier daytime room and confirm global ForceInvalidateLocal stays 0 while room shadow bias applies.
		for (int32 Step = 0; Step < 60; ++Step)
		{
			Weather->Tick(0.05f);
		}
		const TArray<float> Inside = Read();
		TestEqual(TEXT("The city never forces global local-VSM invalidation"), Inside[0], 0.0f);
		TestEqual(TEXT("The room has its sharper sun shadow"), Inside[1], -0.5f, 1e-3f);
	}
	const TArray<float> After = Read();
	for (int32 Index = 0; Index < Before.Num(); ++Index)
	{
		TestEqual(*FString::Printf(TEXT("%s is as it was before the city"), Names[Index]), After[Index], Before[Index], 1e-3f);
	}
	{
		// A world without the city's air never touches them, though the same subsystem runs there.
		FMurimScopedTestWorld Plain(true);
		UMurimTimeWeatherSubsystem* const Weather =
		    Plain.World ? Plain.World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
		if (TestNotNull(TEXT("The clock runs outside the city"), Weather))
		{
			bool bChanged = false;
			for (int32 Step = 0; Step < 120; ++Step)
			{
				Weather->Tick(0.05f);
				bChanged |= Read() != Before;
			}
			TestFalse(TEXT("No other world gets the city's shadow settings"), bChanged);
		}
	}
	Lumen->Unset(ECVF_SetByCode);
	return true;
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
	Mode->SetPlayMode(EMurimPlayMode::Inspection); // This test places the free camera itself
	TestTrue(TEXT("The map selects its own data"),
	         UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings);
	TestTrue(TEXT("The city's atmosphere is active"), Weather->GetAtmosphereProfile().bActive);
	TestTrue(TEXT("The shelter grid is complete"), Weather->CanActivateCityShelterGrid());
	UNiagaraComponent* const Bank = CheckBankRunoff(*this, *Weather);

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
		const FMurimAirState& Dawn = Weather->GetAtmosphereProfile().States[1][0];
		const FPostProcessSettings& Settings = Grade->Settings;
		TestTrue(TEXT("The city limits blur on a fast turn"), Settings.bOverride_MotionBlurMax);
		TestEqual(TEXT("The blur limit is in percent of screen width"), Settings.MotionBlurMax, 0.45f);
		TestEqual(TEXT("The existing shutter still softens slower motion"), Settings.MotionBlurAmount, 0.25f);
		TestTrue(TEXT("The city drives the shadow grade"),
		         Settings.bOverride_ColorGainShadows && Settings.bOverride_ColorOffsetShadows);
		TestTrue(TEXT("Dawn gain reaches only the shadow band"),
		         Settings.ColorGainShadows.Equals(FVector4(Dawn.ShadowGain[0], Dawn.ShadowGain[1], Dawn.ShadowGain[2], 1), 1e-4));
		TestTrue(TEXT("Dawn lift keeps a neutral master offset"),
		         Settings.ColorOffsetShadows.Equals(FVector4(Dawn.ShadowLift[0], Dawn.ShadowLift[1], Dawn.ShadowLift[2], 0), 1e-4));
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
	CheckShedsAndLampBounce(*this, *Mode, *Weather, *Map.World, Grade);
	if (Bank)
	{
		Weather->SetPaused(false);
		Weather->ForceClockState(1, EMurimSeason::Spring, 3, 21600);
		Weather->ForceWeather(EMurimWeatherState::Rain, true);
		Weather->ResolveWorldBindings();
		const uint64 Uploads = Weather->GetLocalVfxArrayUploadCount();
		Weather->Tick(0.05f);
		TestTrue(TEXT("Rebind keeps the placed component"), CheckBankRunoff(*this, *Weather) == Bank);
		const FNiagaraVariable Scale(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SpawnRateScale);
		auto Rate = [&]() { return Bank->GetOverrideParameters().GetParameterValueOrDefault<float>(Scale, -1.0f); };
		TestTrue(TEXT("Rain enables bank flow after rebind"), Rate() >= 0.89f);
		Weather->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
		Weather->ForceWeather(EMurimWeatherState::Snow, true);
		Weather->Tick(0.05f);
		TestEqual(TEXT("No winter runoff"), Rate(), 0.0f);
		TestEqual(TEXT("No per-tick site uploads"), Weather->GetLocalVfxArrayUploadCount(), Uploads);
	}
	CheckWindowLight(*this, *Map.World, *Weather);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimBootGcOwnershipTest, "Murim.Boot.GcPauseOwnership", CrossingsTestFlags)

bool FMurimBootGcOwnershipTest::RunTest(const FString& Parameters)
{
	if (!TestNotNull(TEXT("GEngine available"), GEngine))
	{
		return false;
	}
	const bool bOriginallyPaused = GEngine->IsGarbageCollectionPaused();
	if (bOriginallyPaused)
	{
		GEngine->ResumeGarbageCollection();
	}
	MurimBootGc::ReleasePause();

	// 1. Pre-existing unrelated GC pause must not be claimed or released by MurimBootGc.
	GEngine->PauseGarbageCollection();
	TestFalse(TEXT("AcquirePause refuses pre-existing pause"), MurimBootGc::AcquirePause());
	TestFalse(TEXT("Ownership stays false on pre-existing pause"), MurimBootGc::IsPauseOwned());
	TestFalse(TEXT("ReleasePause does not release pre-existing pause"), MurimBootGc::ReleasePause());
	TestTrue(TEXT("Pre-existing GC pause remains intact"), GEngine->IsGarbageCollectionPaused());
	GEngine->ResumeGarbageCollection();

	// 2. Owned pause releases cleanly once, and repeated cleanup never disturbs a subsequent unrelated pause.
	TestTrue(TEXT("AcquirePause acquires unpaused GC"), MurimBootGc::AcquirePause());
	TestTrue(TEXT("Ownership is tracked"), MurimBootGc::IsPauseOwned());
	TestTrue(TEXT("GEngine GC is paused"), GEngine->IsGarbageCollectionPaused());
	TestFalse(TEXT("Second AcquirePause is a no-op"), MurimBootGc::AcquirePause());
	TestTrue(TEXT("First ReleasePause releases owned pause"), MurimBootGc::ReleasePause());
	TestFalse(TEXT("Ownership cleared after release"), MurimBootGc::IsPauseOwned());
	TestFalse(TEXT("GEngine GC resumed after owned release"), GEngine->IsGarbageCollectionPaused());

	GEngine->PauseGarbageCollection();
	TestFalse(TEXT("Repeated ReleasePause is idempotent"), MurimBootGc::ReleasePause());
	TestTrue(TEXT("Subsequent unrelated GC pause remains intact"), GEngine->IsGarbageCollectionPaused());
	GEngine->ResumeGarbageCollection();

	if (bOriginallyPaused)
	{
		GEngine->PauseGarbageCollection();
	}
	return true;
}

namespace
{
bool HasLoadedVisibleDetailSublevel(const UWorld* World)
{
	if (!World)
	{
		return false;
	}
	bool bFound = false;
	for (const ULevelStreaming* Streaming : World->GetStreamingLevels())
	{
		if (!Streaming)
		{
			continue;
		}
		const FString ShortName = FPackageName::GetShortName(UWorld::RemovePIEPrefix(Streaming->GetWorldAssetPackageName()));
		if (ShortName == TEXT("L_ShuangjinCrossings_Detail"))
		{
			bFound = true;
			if (!Streaming->IsLevelLoaded() || !Streaming->IsLevelVisible())
			{
				return false;
			}
		}
	}
	return bFound;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsDeferredBootTest, "Murim.Crossings.DeferredBootAndDetailReadiness",
                                 CrossingsTestFlags)

bool FMurimCrossingsDeferredBootTest::RunTest(const FString& Parameters)
{
	// 1. Failed Detail readiness must prevent entering LiveCity and keep the player on TitleScreen.
	FScopedCrossingsWorld Map;
	if (!TestTrue(TEXT("Crossings loads without pre-flushing Detail"), Map.Load(/*bFlushDetail=*/false)))
	{
		return false;
	}
	AMurimGameMode* const Mode = Map.World->GetAuthGameMode<AMurimGameMode>();
	UMurimTimeWeatherSubsystem* const Weather = Map.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	if (!TestNotNull(TEXT("GameMode"), Mode) || !TestNotNull(TEXT("TimeWeather"), Weather))
	{
		return false;
	}
	TestFalse(TEXT("Detail sublevel starts unloaded before StartNewSession"), HasLoadedVisibleDetailSublevel(Map.World));
	AddExpectedError(TEXT("Aborting StartNewSession: Detail sublevel is not ready"),
	                 EAutomationExpectedErrorFlags::Contains, 1);
	AMurimGameMode::SetForceDetailLoadFailureForTest(true);
	Mode->StartNewSession();
	AMurimGameMode::SetForceDetailLoadFailureForTest(false);
	TestEqual(TEXT("Failed Detail stream keeps session on TitleScreen"), Mode->GetSessionState(),
	          EMurimGameSessionState::TitleScreen);

	// 2. Immediate StartNewSession flushes Detail synchronously, verifies readiness, and binds streamed actors.
	Mode->StartNewSession();
	TestEqual(TEXT("Immediate Start transitions to LiveCity"), Mode->GetSessionState(), EMurimGameSessionState::LiveCity);
	TestTrue(TEXT("Detail sublevel is loaded and visible after StartNewSession"),
	         HasLoadedVisibleDetailSublevel(Map.World));
	TestTrue(TEXT("Streamed practical lights bound"), Weather->GetShadowCastingUrbanLightCount() > 0);
	const USpotLightComponent* const Window = FindWindowLight(*Map.World);
	TestTrue(TEXT("The streamed window lights turn on at session start"), Window && Window->IsVisible() && Window->Intensity > 0.0f);
	TestNotNull(TEXT("Hero spawned for LiveCity"), Mode->GetHero());

	// 3. Production async shelter preload path genuinely dispatches a TFuture, consumes it on demand, and tears down cleanly in flight.
	Weather->ResetShelterDataForDeferredTest();
	Weather->BeginAsyncShelterGridPreloadForTest();
	TestTrue(TEXT("Async shelter preload dispatches a live background future"),
	         Weather->HasPendingShelterBuildForTest());
	TestTrue(TEXT("Async shelter preload populates roof boxes on demand"),
	         Weather->GetShelterRoofBoxesFloat4().Num() > 0);
	TestEqual(TEXT("Async shelter preload populates prefix grid"), Weather->GetShelterCellOffsets().Num(),
	          MurimConfigLimits::ShelterGridPrefixCount);
	TestFalse(TEXT("Consuming async shelter data clears the pending future"),
	          Weather->HasPendingShelterBuildForTest());
	Weather->ResetShelterDataForDeferredTest();
	Weather->BeginAsyncShelterGridPreloadForTest();
	TestTrue(TEXT("Second async shelter preload is in flight before world teardown"),
	         Weather->HasPendingShelterBuildForTest());
	return true; // ~FScopedCrossingsWorld tears down the world while PendingShelterBuild is genuinely in flight.
}

#endif
