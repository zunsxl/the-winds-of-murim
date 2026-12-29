#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Automation/MurimMotionPngQueue.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/LightComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "Scalability.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Settings/MurimUserSettings.h"
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimUISubsystem.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
constexpr EAutomationTestFlags GMurimPlaytestHookTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FScopedTempDir
{
	FString DirPath;

	explicit FScopedTempDir(const TCHAR* Prefix)
	{
		DirPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
		                          FString::Printf(TEXT("%s_%s"), Prefix, *FGuid::NewGuid().ToString()));
		IFileManager::Get().MakeDirectory(*DirPath, true);
	}

	~FScopedTempDir()
	{
		if (!DirPath.IsEmpty())
		{
			IFileManager::Get().DeleteDirectory(*DirPath, false, true);
		}
	}

	FString File(const TCHAR* Name) const
	{
		return FPaths::Combine(DirPath, Name);
	}
};

struct FScopedCaptureArtifacts
{
	FString OutDir;
	TArray<FString> FilesToDelete;
	TArray<FString> DirsToDelete;

	FScopedCaptureArtifacts() : OutDir(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PlaytestCaptures"))) {}

	FString TrackFile(const FString& CleanName)
	{
		const FString FullPath = FPaths::Combine(OutDir, CleanName);
		IFileManager::Get().Delete(*FullPath, false, true);
		FilesToDelete.Add(FullPath);
		return FullPath;
	}

	FString TrackDir(const FString& SubDirName)
	{
		const FString FullPath = FPaths::Combine(OutDir, SubDirName);
		IFileManager::Get().DeleteDirectory(*FullPath, false, true);
		DirsToDelete.Add(FullPath);
		return FullPath;
	}

	~FScopedCaptureArtifacts()
	{
		for (const FString& Path : FilesToDelete)
		{
			IFileManager::Get().Delete(*Path, false, true);
		}
		for (const FString& Dir : DirsToDelete)
		{
			IFileManager::Get().DeleteDirectory(*Dir, false, true);
		}
	}
};

struct FPlaytestHookRig
{
	FMurimScopedTestWorld Scope{false, AMurimGameMode::StaticClass()};
	UWorld* World = nullptr;
	AMurimGameMode* GM = nullptr;
	AMurimPlayerController* PC = nullptr;
	UMurimTimeWeatherSubsystem* TW = nullptr;
	UMurimPlaytestHookSubsystem* Hooks = nullptr;
	UMurimUISubsystem* UI = nullptr;

	explicit FPlaytestHookRig(bool bInitUi = false)
	{
		World = Scope.World;
		if (!World)
		{
			return;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector,
		                                               FRotator::ZeroRotator, SpawnParams);
		if (PC)
		{
			PC->SetAsLocalPlayerController();
		}
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();
		GM = World->GetAuthGameMode<AMurimGameMode>();
		TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		UI = World->GetSubsystem<UMurimUISubsystem>();
		if (bInitUi && UI)
		{
			UI->EnsureUiInitialized();
		}
		if (UGameInstance* GI = World->GetGameInstance())
		{
			Hooks = GI->GetSubsystem<UMurimPlaytestHookSubsystem>();
		}
	}

	bool IsReady() const
	{
		return World && GM && PC && TW && Hooks;
	}

	bool RunInlineScript(const FScopedTempDir& TempDir, const TCHAR* Filename, const FString& JsonBody,
	                     int32 MaxTicks = 400, bool bTickWorldSubsystems = true) const
	{
		const FString ScriptPath = TempDir.File(Filename);
		if (!FFileHelper::SaveStringToFile(JsonBody, *ScriptPath))
		{
			return false;
		}
		const bool bLoaded = Hooks->LoadPlaytestScriptFromFile(ScriptPath);
		IFileManager::Get().Delete(*ScriptPath, false, true);
		if (!bLoaded)
		{
			return false;
		}
		constexpr float Dt = 1.0f / 60.0f;
		for (int32 Frame = 0; Frame < MaxTicks && Hooks->IsScriptRunning(); ++Frame)
		{
			Hooks->Tick(Dt);
			if (bTickWorldSubsystems)
			{
				if (PC)
				{
					PC->PlayerTick(Dt);
				}
				if (TW)
				{
					TW->Tick(Dt);
				}
			}
			++GFrameCounter;
		}
		return !Hooks->IsScriptRunning();
	}
};

struct FScopedTempViewportClient
{
	UGameViewportClient* PrevViewport = nullptr;
	UGameViewportClient* TempViewport = nullptr;
	bool bInstalled = false;

	FScopedTempViewportClient()
	{
		if (GEngine && !GEngine->GameViewport)
		{
			PrevViewport = GEngine->GameViewport;
			TempViewport = NewObject<UGameViewportClient>(GEngine);
			if (TempViewport)
			{
				TempViewport->AddToRoot();
				GEngine->GameViewport = TempViewport;
				bInstalled = true;
			}
		}
	}

	~FScopedTempViewportClient()
	{
		if (bInstalled && GEngine)
		{
			GEngine->GameViewport = PrevViewport;
		}
		if (TempViewport)
		{
			TempViewport->RemoveFromRoot();
			TempViewport = nullptr;
		}
	}

	UGameViewportClient* Active() const
	{
		return GEngine ? GEngine->GameViewport.Get() : nullptr;
	}
};

AActor* SpawnSolidBox(UWorld* World, const FVector& CenterCm, const FVector& ExtentCm)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* BoxActor = World->SpawnActor<AActor>(AActor::StaticClass(), CenterCm, FRotator::ZeroRotator, Params);
	UBoxComponent* Box = NewObject<UBoxComponent>(BoxActor, TEXT("TestSolidBox"));
	Box->SetBoxExtent(ExtentCm);
	Box->SetCollisionProfileName(TEXT("BlockAll"));
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Box->SetCollisionResponseToChannel(ECC_MurimGhostCamera, ECR_Block);
	Box->RegisterComponent();
	BoxActor->SetRootComponent(Box);
	BoxActor->SetActorLocation(CenterCm);
	return BoxActor;
}

UNiagaraComponent* SpawnTaggedVfx(UWorld* World, FName Tag, const TCHAR* Name)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, Params);
	Actor->Tags.Add(Tag);
	UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(Actor, Name);
	Comp->SetForceSolo(true);
	Comp->bAutoActivate = false;
	Comp->RegisterComponent();
	Actor->SetRootComponent(Comp);
	return Comp;
}

bool ParseJsonString(const FString& Text, TSharedPtr<FJsonObject>& OutObj)
{
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	return FJsonSerializer::Deserialize(Reader, OutObj) && OutObj.IsValid();
}
} // namespace

// Extracted from MurimPlaytestHookSubsystem.cpp: preserves exact test name and verifies multi-depth PNG queue drain.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMotionPngTest, "MurimGame.Crossings.MotionPng", GMurimPlaytestHookTestFlags)

bool FMurimMotionPngTest::RunTest(const FString& Parameters)
{
	const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), FGuid::NewGuid().ToString());
	if (!TestTrue(TEXT("Unique test directory"), IFileManager::Get().MakeDirectory(*Dir, true)))
	{
		return false;
	}
	const FIntPoint Size(97, 61);
	auto Pixels = [Size](int32 Index)
	{
		TArray<FColor> Bitmap;
		for (int32 I = 0; I < Size.X * Size.Y; ++I)
		{
			Bitmap.Add(FColor(uint8(I), uint8(I / Size.X), uint8(Index)));
		}
		return Bitmap;
	};
	auto Path = [&Dir](int32 I) { return FPaths::Combine(Dir, FString::Printf(TEXT("frame_%06d.png"), I)); };
	auto Meta = [](int32 I) { return FString::Printf(TEXT("{\"frameIndex\":%d}"), I); };
	constexpr int32 Frames = 2 * FMurimMotionPngQueue::MaxPending + 1;
	FMurimMotionPngQueue Queue;
	for (int32 I = 0; I < Frames; ++I)
	{
		TestTrue(TEXT("Within exact frame limit"), Queue.BeginRequest(I, Frames, 70 + 2 * I, Path(I)));
		Queue.Submit(Meta(I), Size, Pixels(I));
	}
	TestTrue(TEXT("More than two queue depths drain"), Queue.Finish(Frames, true).IsEmpty());
	FMurimMotionPngQueue Duplicate;
	Duplicate.BeginRequest(0, 1, 1, Path(0));
	Duplicate.Submit(Meta(Frames), Size, Pixels(Frames));
	TestFalse(TEXT("Existing evidence is protected"), Duplicate.Finish(1, true).IsEmpty());
	FMurimMotionPngQueue Incomplete;
	Incomplete.BeginRequest(0, 1, 1, Path(Frames));
	Incomplete.Submit(Meta(Frames), Size, Pixels(Frames));
	TestFalse(TEXT("Missing record_end fails after draining"), Incomplete.Finish(1, false).IsEmpty());
	for (int32 I = 0; I <= Frames; ++I)
	{
		const FString Filename = Path(I);
		const FString Sidecar = FPaths::ChangeExtension(Filename, TEXT("meta.json"));
		TArray64<uint8> Expected;
		const TArray<FColor> Source = Pixels(I);
		FImageUtils::PNGCompressImageArray(Size.X, Size.Y, Source, Expected);
		TArray64<uint8> Actual;
		FString Json;
		TestTrue(TEXT("Identical PNG bytes"),
		         !Expected.IsEmpty() && FFileHelper::LoadFileToArray(Actual, *Filename) && Actual == Expected);
		TestTrue(TEXT("Matching metadata"), FFileHelper::LoadFileToString(Json, *Sidecar) && Json == Meta(I));
		IFileManager::Get().Delete(*Filename);
		IFileManager::Get().Delete(*Sidecar);
	}
	TestTrue(TEXT("No partial files remain"), IFileManager::Get().DeleteDirectory(*Dir));
	return !HasAnyErrors();
}

// Extracted & expanded from MurimPlaytestHookSubsystem.cpp: verifies FMurimMotionPngQueue integrity & edge failures.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMotionPngIntegrityTest, "MurimGame.Crossings.MotionPngIntegrity",
                                 GMurimPlaytestHookTestFlags)

bool FMurimMotionPngIntegrityTest::RunTest(const FString& Parameters)
{
	const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), FGuid::NewGuid().ToString());
	const FString Path = FPaths::Combine(Dir, TEXT("frame_000000.png"));
	const FString Sidecar = FPaths::ChangeExtension(Path, TEXT("meta.json"));
	const FString Part = Sidecar + TEXT(".part");
	const TArray<FColor> Pixels{FColor::White};

	FMurimMotionPngQueue Missing;
	TestTrue(TEXT("First request"), Missing.BeginRequest(0, 1, 10, Path));
	TestTrue(TEXT("Exact callback"), Missing.MatchesRequest(0, 10, Path, Path));
	TestFalse(TEXT("Late callback"), Missing.MatchesRequest(0, 11, Path, Path));
	TestFalse(TEXT("Wrong frame"), Missing.MatchesRequest(1, 10, Path, Path));
	TestFalse(TEXT("Pending path changed"), Missing.MatchesRequest(0, 10, Sidecar, Path));
	TestFalse(TEXT("Request replaced"), Missing.MatchesRequest(0, 10, Path, Sidecar));
	Missing.RejectViewport();
	TestFalse(TEXT("A failed take releases its request"), Missing.HasRequest());
	TestFalse(TEXT("No frames after a failure"), Missing.BeginRequest(0, 1, 12, Path));
	// Submit after failure must preserve first cause without crashing.
	Missing.Submit(FString(TEXT("{}")), FIntPoint(1, 1), Pixels);
	TestTrue(TEXT("First cause is kept"), Missing.Finish(1, true).Contains(TEXT("viewport")));

	FMurimMotionPngQueue Capped;
	Capped.BeginRequest(0, 1, 10, Path);
	Capped.Submit(FString(TEXT("{}")), FIntPoint(1, 1), Pixels);
	TestFalse(TEXT("Additional sample rejected"), Capped.BeginRequest(1, 1, 11, Path));
	TestFalse(TEXT("Truncation fails"), Capped.Finish(1, true).IsEmpty());

	// Duplicate BeginRequest while HasRequest() is true.
	{
		FMurimMotionPngQueue DupReq;
		TestTrue(TEXT("Initial request succeeds"), DupReq.BeginRequest(0, 2, 20, Path));
		TestTrue(TEXT("HasRequest true after BeginRequest"), DupReq.HasRequest());
		TestFalse(TEXT("Duplicate BeginRequest while active rejected"), DupReq.BeginRequest(0, 2, 21, Path));
		TestFalse(TEXT("HasRequest cleared on duplicate failure"), DupReq.HasRequest());
		TestFalse(TEXT("Finish reports duplicate failure"), DupReq.Finish(1, true).IsEmpty());
	}

	// Out-of-order and negative indices.
	{
		FMurimMotionPngQueue OutOfOrder;
		TestFalse(TEXT("Out-of-order index 2 rejected"), OutOfOrder.BeginRequest(2, 4, 30, Path));
		TestFalse(TEXT("Out-of-order queue reports failure"), OutOfOrder.Finish(1, true).IsEmpty());

		FMurimMotionPngQueue NegIdx;
		TestFalse(TEXT("Negative index -1 rejected"), NegIdx.BeginRequest(-1, 4, 31, Path));
		TestFalse(TEXT("Negative index queue reports failure"), NegIdx.Finish(1, true).IsEmpty());
	}

	// Submit edge cases: empty JSON, empty pixels, mismatched dimensions, no active request.
	{
		FMurimMotionPngQueue EmptyJson;
		TestTrue(TEXT("EmptyJson request"), EmptyJson.BeginRequest(0, 2, 40, Path));
		EmptyJson.Submit(FString(), FIntPoint(1, 1), Pixels);
		TestFalse(TEXT("Empty JSON rejected"), EmptyJson.Finish(1, true).IsEmpty());

		FMurimMotionPngQueue EmptyPixels;
		TestTrue(TEXT("EmptyPixels request"), EmptyPixels.BeginRequest(0, 2, 41, Path));
		EmptyPixels.Submit(FString(TEXT("{}")), FIntPoint(1, 1), TArray<FColor>{});
		TestFalse(TEXT("Empty pixels rejected"), EmptyPixels.Finish(1, true).IsEmpty());

		FMurimMotionPngQueue BadSize;
		TestTrue(TEXT("BadSize request"), BadSize.BeginRequest(0, 2, 42, Path));
		BadSize.Submit(FString(TEXT("{}")), FIntPoint(2, 2), Pixels);
		TestFalse(TEXT("Mismatched pixel count rejected"), BadSize.Finish(1, true).IsEmpty());

		FMurimMotionPngQueue NoRequest;
		NoRequest.Submit(FString(TEXT("{}")), FIntPoint(1, 1), Pixels);
		TestFalse(TEXT("Submit without request fails"), NoRequest.Finish(1, true).IsEmpty());
	}

	// Finish(0, true) on empty queue and Finish with dangling HasRequest.
	{
		FMurimMotionPngQueue ZeroFrames;
		TestFalse(TEXT("Finish(0, true) on empty queue fails"), ZeroFrames.Finish(0, true).IsEmpty());

		FMurimMotionPngQueue Dangling;
		TestTrue(TEXT("Dangling BeginRequest"), Dangling.BeginRequest(0, 2, 50, Path));
		TestFalse(TEXT("Finish with dangling HasRequest fails"), Dangling.Finish(1, true).IsEmpty());
	}

	if (!TestTrue(TEXT("Unique test directory"), IFileManager::Get().MakeDirectory(*Dir, true)))
	{
		return false;
	}
	{
		FMurimMotionPngQueue Abandoned;
		Abandoned.BeginRequest(0, 1, 10, Path);
		Abandoned.Submit(FString(TEXT("{}")), FIntPoint(1, 1), Pixels);
	}
	TestFalse(TEXT("An abandoned encode is joined and never published"), IFileManager::Get().FileExists(*Path));

	// Pre-existing .meta.json blocks publication cleanly and preserves original sidecar.
	TestTrue(TEXT("Pre-existing sidecar written"), FFileHelper::SaveStringToFile(TEXT("{\"existing\":true}"), *Sidecar));
	{
		FMurimMotionPngQueue PreExistingMeta;
		PreExistingMeta.BeginRequest(0, 1, 10, Path);
		PreExistingMeta.Submit(FString(TEXT("{\"new\":true}")), FIntPoint(1, 1), Pixels);
		TestFalse(TEXT("Pre-existing sidecar blocks publication"), PreExistingMeta.Finish(1, true).IsEmpty());
		TestFalse(TEXT("No PNG written when sidecar already exists"), IFileManager::Get().FileExists(*Path));
		FString KeptMeta;
		TestTrue(TEXT("Pre-existing sidecar content preserved"),
		         FFileHelper::LoadFileToString(KeptMeta, *Sidecar) && KeptMeta == TEXT("{\"existing\":true}"));
	}
	IFileManager::Get().Delete(*Sidecar);

	TestTrue(TEXT("Blocked sidecar"), FFileHelper::SaveStringToFile(TEXT("occupied"), *Part));
	FMurimMotionPngQueue Blocked;
	Blocked.BeginRequest(0, 1, 10, Path);
	Blocked.Submit(FString(TEXT("{}")), FIntPoint(1, 1), Pixels);
	TestFalse(TEXT("Publication failed"), Blocked.Finish(1, true).IsEmpty());
	TestFalse(TEXT("No unpaired PNG"), IFileManager::Get().FileExists(*Path));
	TestFalse(TEXT("No final sidecar"), IFileManager::Get().FileExists(*Sidecar));
	FString Existing;
	TestTrue(TEXT("Original file preserved"),
	         FFileHelper::LoadFileToString(Existing, *Part) && Existing == TEXT("occupied"));
	IFileManager::Get().Delete(*Part);
	TestTrue(TEXT("No other files remain"), IFileManager::Get().DeleteDirectory(*Dir));
	return !HasAnyErrors();
}

// Extracted & expanded from MurimPlaytestHookSubsystem.cpp: preset/method helpers + BuildCaptureMetaJson sidecar audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCaptureMetadataTest, "MurimGame.Crossings.CaptureMetadata",
                                 GMurimPlaytestHookTestFlags)

bool FMurimCaptureMetadataTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	for (int32 Level = 0; Level <= 4; ++Level)
	{
		Scalability::FQualityLevels Levels(false);
		Levels.SetFromSingleQualityLevel(Level);
		Levels.ResolutionQuality = 100.0f;
		TestEqual(TEXT("Independent scale preserves the preset"),
		          UMurimPlaytestHookSubsystem::MatchGraphicsPresetForTest(Levels, 100.0f, 100.0f), Level);
		TestEqual(TEXT("Scale cvar mismatch is visible"),
		          UMurimPlaytestHookSubsystem::MatchGraphicsPresetForTest(Levels, 100.0f, 75.0f), INDEX_NONE);
		Levels.ResolutionQuality = 75.0f;
		TestEqual(TEXT("Scale group mismatch is visible"),
		          UMurimPlaytestHookSubsystem::MatchGraphicsPresetForTest(Levels, 100.0f, 100.0f), INDEX_NONE);
		Levels.ShadowQuality = (Level + 1) % 5;
		TestEqual(TEXT("Mixed groups are never the requested preset"),
		          UMurimPlaytestHookSubsystem::MatchGraphicsPresetForTest(Levels, 75.0f, 75.0f), INDEX_NONE);
	}
	TestEqual(TEXT("Normal viewport"), FString(UMurimPlaytestHookSubsystem::CaptureMethodForTest(false, false, false)),
	          FString(TEXT("playerViewport")));
	TestEqual(TEXT("Offscreen viewport"),
	          FString(UMurimPlaytestHookSubsystem::CaptureMethodForTest(false, false, true)),
	          FString(TEXT("offscreenViewport")));
	TestEqual(TEXT("Fallback takes precedence"),
	          FString(UMurimPlaytestHookSubsystem::CaptureMethodForTest(false, true, true)),
	          FString(TEXT("sceneCapture")));
	TestEqual(TEXT("UI-only capture"), FString(UMurimPlaytestHookSubsystem::CaptureMethodForTest(true, true, false)),
	          FString(TEXT("uiOnly")));

	// Exercise BuildCaptureMetaJson & WriteCaptureMetaSidecar with live doors, sun, weather VFX, hero & PT-13 bounds.
	FPlaytestHookRig Rig(/*bInitUi=*/true);
	if (!TestTrue(TEXT("CaptureMetadata rig ready"), Rig.IsReady()))
	{
		return false;
	}
	ADirectionalLight* Sun = Rig.World->SpawnActor<ADirectionalLight>();
	Sun->Tags.Add(MurimSceneTags::SunLight);
	Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	APointLight* HallLamp =
	    Rig.World->SpawnActor<APointLight>(FVector(8940.0, -980.0, 1300.0), FRotator::ZeroRotator);
	HallLamp->Tags.Add(MurimSceneTags::UrbanLight);
	HallLamp->GetLightComponent()->SetIntensity(1000.0f);
	SpawnTaggedVfx(Rig.World, MurimSceneTags::RainVfx, TEXT("MetaRainVfx"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::SnowVfx, TEXT("MetaSnowVfx"));

	AMurimDoorActor* Door = Rig.World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec DoorSpec;
	DoorSpec.DoorId = TEXT("Meta_Door_01");
	DoorSpec.BuildingId = TEXT("Meta_Bld");
	DoorSpec.Variant = EMurimDoorVariant::SingleHinged;
	DoorSpec.LocationCm = FVector(500.0, 0.0, 200.0);
	Door->InitializeFromSpec(DoorSpec);
	if (UMurimDoorRegistrySubsystem* DoorReg = Rig.World->GetSubsystem<UMurimDoorRegistrySubsystem>())
	{
		DoorReg->RegisterDoor(Door);
	}
	Door->ToggleDoor();
	Door->StepDoor(0.25f, false);

	Rig.TW->ResolveWorldBindings();
	Rig.GM->StartNewSession();
	Rig.TW->SetLampTestWeights(0.8f, 0.6f);
	Rig.UI->GetSettingsModalWidget();
	Rig.UI->GetPassTimeModalWidget();

	const FScopedTempDir TempDir(TEXT("CaptureMeta"));
	const FString PngPath = TempDir.File(TEXT("_PT-13-st-cam-hover.png"));
	FString MetaJson;
	TestTrue(TEXT("BuildCaptureMetaJson succeeds for ghost camera + PT-13 settings"),
	         Rig.Hooks->BuildCaptureMetaJsonForTest(PngPath, FIntPoint(1920, 1080), false, MetaJson));
	TSharedPtr<FJsonObject> Parsed;
	if (TestTrue(TEXT("Capture meta JSON parses"), ParseJsonString(MetaJson, Parsed)))
	{
		TestTrue(TEXT("Capture meta has cameraPose"), Parsed->HasTypedField<EJson::Object>(TEXT("cameraPose")));
		TestTrue(TEXT("Capture meta has actorPose"), Parsed->HasTypedField<EJson::Object>(TEXT("actorPose")));
		TestTrue(TEXT("Capture meta has openDoors"), Parsed->HasTypedField<EJson::Array>(TEXT("openDoors")));
		TestTrue(TEXT("Capture meta has sunRenderedDeg"), Parsed->HasTypedField<EJson::Number>(TEXT("sunRenderedDeg")));
		TestTrue(TEXT("Capture meta has occlusion"), Parsed->HasTypedField<EJson::Object>(TEXT("occlusion")));
		TestTrue(TEXT("Capture meta has overrides"), Parsed->HasTypedField<EJson::Object>(TEXT("overrides")));
	}

	const FString PassPngPath = TempDir.File(TEXT("_PT-13-st-pass-hover.png"));
	TestTrue(TEXT("WriteCaptureMetaSidecar succeeds for PT-13 pass time uiOnly"),
	         Rig.Hooks->WriteCaptureMetaSidecarForTest(PassPngPath, FIntPoint(1920, 1080), true));
	const FString PassSidecar = FPaths::ChangeExtension(PassPngPath, TEXT("meta.json"));
	FString DiskMeta;
	TestTrue(TEXT("Sidecar written on disk with uiOnly method"),
	         FFileHelper::LoadFileToString(DiskMeta, *PassSidecar) && DiskMeta.Contains(TEXT("\"uiOnly\"")));
	TestFalse(TEXT("WriteCaptureMetaSidecar rejects empty path"),
	          Rig.Hooks->WriteCaptureMetaSidecarForTest(FString(), FIntPoint(1920, 1080), true));

	// Hero active branch of AppendViewerPose / AppendHeroPose.
	Rig.GM->SetPlayMode(EMurimPlayMode::Hero);
	FString HeroMetaJson;
	TestTrue(TEXT("BuildCaptureMetaJson succeeds while hero is active"),
	         Rig.Hooks->BuildCaptureMetaJsonForTest(TempDir.File(TEXT("hero_shot.png")), FIntPoint(1920, 1080), false,
	                                                HeroMetaJson));
	TestTrue(TEXT("Hero capture metadata records hero actor kind"), HeroMetaJson.Contains(TEXT("\"hero\"")));
	TestTrue(TEXT("Hero capture metadata records shoulderDistanceCm"),
	         HeroMetaJson.Contains(TEXT("\"shoulderDistanceCm\"")));

	Rig.TW->SetLampTestWeights(TOptional<float>(), TOptional<float>());
	return !HasAnyErrors();
}

// Script loader validation, step parser fields, batch multi-script advancement, and console commands.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimPlaytestHookLoaderAndBatchTest,
                                 "MurimGame.Runtime.PlaytestHookScriptLoaderAndBatch", GMurimPlaytestHookTestFlags)

bool FMurimPlaytestHookLoaderAndBatchTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	FPlaytestHookRig Rig;
	if (!TestTrue(TEXT("LoaderAndBatch rig ready"), Rig.IsReady()))
	{
		return false;
	}
	const FScopedTempDir TempDir(TEXT("HookLoader"));

	// Negative LoadPlaytestScriptFromFile cases (warning-only, zero LogError).
	TestFalse(TEXT("Reject empty script path"), Rig.Hooks->LoadPlaytestScriptFromFile(TEXT("")));
	TestFalse(TEXT("Reject missing script path"), Rig.Hooks->LoadPlaytestScriptFromFile(TempDir.File(TEXT("nope.json"))));
	TestFalse(TEXT("Reject path traversal"), Rig.Hooks->LoadPlaytestScriptFromFile(TEXT("../../../../outside.json")));

	const FString BadJsonPath = TempDir.File(TEXT("malformed.json"));
	FFileHelper::SaveStringToFile(TEXT("{not valid json"), *BadJsonPath);
	TestFalse(TEXT("Reject malformed JSON"), Rig.Hooks->LoadPlaytestScriptFromFile(BadJsonPath));

	const FString NoStepsPath = TempDir.File(TEXT("no_steps.json"));
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"id\":\"NO-STEPS\"}"), *NoStepsPath);
	TestFalse(TEXT("Reject script without steps array"), Rig.Hooks->LoadPlaytestScriptFromFile(NoStepsPath));

	const FString EmptyStepsPath = TempDir.File(TEXT("empty_steps.json"));
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"steps\":[{\"target\":\"missing_op\"}]}"), *EmptyStepsPath);
	TestFalse(TEXT("Empty effective steps does not start script"), Rig.Hooks->LoadPlaytestScriptFromFile(EmptyStepsPath));
	TestEqual(TEXT("Step without op is skipped"), Rig.Hooks->GetStepCount(), 0);

	// Rich valid script exercising step parser fields: resolution header, window/boardId aliases, waypoints, v0.1.4 fields.
	const FString RichScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"RICH-PARSE\",\"resolution\":[1280,720],\"kind\":\"Assert\",\"steps\":["
	         "{\"op\":\"wait_frames\",\"frames\":1,\"window\":\"w1\",\"boardId\":\"B1\",\"boardFile\":\"b.json\","
	         "\"flightSpeed\":750,\"renderScale\":85,\"sharpness\":0.4,\"invertLookY\":true,\"customHours\":3,"
	         "\"alt\":true,\"ctrl\":true,\"upscaler\":\"TSR\",\"wheel\":2,\"sensitivity\":1.25,\"width\":1280,"
	         "\"height\":720,\"minValue\":0,\"maxValue\":1,\"blossomPetal\":0,\"sunlitMote\":0,\"firefly\":0,"
	         "\"windGust\":0,\"valleyMist\":0,\"rain\":0,\"snow\":0,\"autumnLeaves\":0,\"tolerance\":0.1,"
	         "\"tab\":\"Camera\",\"controlType\":\"Slider\",\"state\":\"Hover\",\"cursor\":\"Default\","
	         "\"routeId\":\"R1\",\"subjectId\":\"S1\",\"requestedPreset\":\"High\",\"expectedEffectivePreset\":\"High\","
	         "\"clipStem\":\"C1\",\"fps\":60,\"maxFrames\":10,\"stepSpeedCmPerSec\":500,"
	         "\"waypointsCm\":[[0,0,300],[100,0,300],[1,2]]},"
	         "{\"op\":\"wait_seconds\",\"durationSec\":0.01}]}");
	const FString RichPath = TempDir.File(TEXT("rich.json"));
	FFileHelper::SaveStringToFile(RichScript, *RichPath);
	TestTrue(TEXT("Rich script loaded cleanly"), Rig.Hooks->LoadPlaytestScriptFromFile(RichPath));
	TestEqual(TEXT("Parsed 2 steps"), Rig.Hooks->GetStepCount(), 2);
	TestTrue(TEXT("IsTickable true while running"), Rig.Hooks->IsTickable());
	for (int32 Frame = 0; Frame < 60 && Rig.Hooks->IsScriptRunning(); ++Frame)
	{
		Rig.Hooks->Tick(1.0f / 60.0f);
	}
	TestFalse(TEXT("Rich script finished cleanly"), Rig.Hooks->IsScriptRunning());
	TestTrue(TEXT("Rich script passed"), Rig.Hooks->DidScriptPass());

	// Negative batch manifest validation.
	TestFalse(TEXT("Reject missing batch manifest"),
	          Rig.Hooks->LoadPlaytestBatchFromFile(TempDir.File(TEXT("missing_batch.json"))));
	const FString BadSchemaBatch = TempDir.File(TEXT("bad_schema_batch.json"));
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":0,\"scripts\":[]}"), *BadSchemaBatch);
	TestFalse(TEXT("Reject schemaVersion 0 batch"), Rig.Hooks->LoadPlaytestBatchFromFile(BadSchemaBatch));
	const FString NoArrBatch = TempDir.File(TEXT("no_arr_batch.json"));
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1}"), *NoArrBatch);
	TestFalse(TEXT("Reject batch missing scripts array"), Rig.Hooks->LoadPlaytestBatchFromFile(NoArrBatch));
	TestFalse(TEXT("Reject empty batch list"), Rig.Hooks->LoadPlaytestBatchList({}));

	// Multi-script batch execution including unreadable middle script skip and final quit_app.
	const FString BatchA = TempDir.File(TEXT("batch_a.json"));
	const FString BatchB = TempDir.File(TEXT("batch_b.json"));
	FFileHelper::SaveStringToFile(
	    TEXT("{\"schemaVersion\":1,\"id\":\"B-A\",\"steps\":[{\"op\":\"start_session\"},{\"op\":\"quit_app\"}]}"),
	    *BatchA);
	FFileHelper::SaveStringToFile(
	    TEXT("{\"schemaVersion\":1,\"id\":\"B-B\",\"steps\":[{\"op\":\"wait_frames\",\"frames\":1}]}"), *BatchB);
	TestTrue(TEXT("Loaded multi-script batch list"),
	         Rig.Hooks->LoadPlaytestBatchList({BatchA, TempDir.File(TEXT("missing_mid.json")), BatchB}));
	TestEqual(TEXT("2 scripts remain in batch after loading first"), Rig.Hooks->GetRemainingBatchCount(), 2);
	for (int32 Frame = 0; Frame < 120 && Rig.Hooks->IsScriptRunning(); ++Frame)
	{
		Rig.Hooks->Tick(1.0f / 60.0f);
	}
	TestFalse(TEXT("Entire batch drained cleanly"), Rig.Hooks->IsScriptRunning());
	TestEqual(TEXT("Zero scripts remain after batch completion"), Rig.Hooks->GetRemainingBatchCount(), 0);
	TestFalse(TEXT("Missing middle script marks batch DidAllBatchScriptsPass false"), Rig.Hooks->DidAllBatchScriptsPass());
	TestTrue(TEXT("Batch finalization requests quit cleanly under GIsAutomationTesting"), Rig.GM->WasQuitRequested());

	// Passing 2-script batch manifest from disk.
	const FString ManifestPath = TempDir.File(TEXT("good_batch.json"));
	const FString EscA = BatchA.Replace(TEXT("\\"), TEXT("\\\\"));
	const FString EscB = BatchB.Replace(TEXT("\\"), TEXT("\\\\"));
	FFileHelper::SaveStringToFile(
	    FString::Printf(TEXT("{\"schemaVersion\":1,\"scripts\":[\"%s\",\"%s\"]}"), *EscA, *EscB), *ManifestPath);
	TestTrue(TEXT("Loaded 2-script manifest from disk"), Rig.Hooks->LoadPlaytestBatchFromFile(ManifestPath));
	for (int32 Frame = 0; Frame < 120 && Rig.Hooks->IsScriptRunning(); ++Frame)
	{
		Rig.Hooks->Tick(1.0f / 60.0f);
	}
	TestTrue(TEXT("Clean 2-script batch reports DidAllBatchScriptsPass true"), Rig.Hooks->DidAllBatchScriptsPass());

	// Console commands registered by Initialize(): Murim.ForceSeed & Murim.SetWeather.
	IConsoleManager& CM = IConsoleManager::Get();
	if (IConsoleObject* SeedObj = CM.FindConsoleObject(TEXT("Murim.ForceSeed")))
	{
		IConsoleCommand* SeedCmd = SeedObj->AsCommand();
		if (TestNotNull(TEXT("Murim.ForceSeed command registered"), SeedCmd))
		{
			SeedCmd->Execute({TEXT("424242")}, Rig.World, *GLog);
			TestTrue(TEXT("Murim.ForceSeed sets HasForcedSeed"), Rig.Hooks->HasForcedSeed());
			TestEqual(TEXT("Murim.ForceSeed stores parsed seed"), Rig.Hooks->GetForcedSeed(), 424242ULL);
		}
	}
	if (IConsoleObject* WeatherObj = CM.FindConsoleObject(TEXT("Murim.SetWeather")))
	{
		IConsoleCommand* WeatherCmd = WeatherObj->AsCommand();
		if (TestNotNull(TEXT("Murim.SetWeather command registered"), WeatherCmd))
		{
			WeatherCmd->Execute({TEXT("2")}, Rig.World, *GLog);
			TestEqual(TEXT("Murim.SetWeather(2) sets Rain"), static_cast<uint8>(Rig.TW->GetDisplayWeather()),
			          static_cast<uint8>(EMurimWeatherState::Rain));
			WeatherCmd->Execute({TEXT("0")}, Rig.World, *GLog);
			TestEqual(TEXT("Murim.SetWeather(0) restores Clear"), static_cast<uint8>(Rig.TW->GetDisplayWeather()),
			          static_cast<uint8>(EMurimWeatherState::Clear));
		}
	}

	return !HasAnyErrors();
}

// Exercises DispatchSessionStep, DispatchClockStep, DispatchCameraStep, DispatchInputStep, and UI hook forwarding.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimPlaytestHookDispatchMatrixTest,
                                 "MurimGame.Runtime.PlaytestHookSessionClockCameraInputDispatch",
                                 GMurimPlaytestHookTestFlags)

bool FMurimPlaytestHookDispatchMatrixTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	FPlaytestHookRig Rig(/*bInitUi=*/true);
	if (!TestTrue(TEXT("DispatchMatrix rig ready"), Rig.IsReady()))
	{
		return false;
	}
	const FScopedTempDir TempDir(TEXT("HookDispatch"));
	const FString DispatchSettingsIni = TempDir.File(TEXT("dispatch_settings.ini"));
	UMurimUserSettings::SetPlaytestIniOverrideForTest(TempDir.File(TEXT("dispatch_isolated.ini")));
	if (UMurimSettingsModalWidget* SettingsModal = Rig.UI->GetSettingsModalWidget())
	{
		SettingsModal->SetConfigIniOverride(DispatchSettingsIni);
	}

	// Session, clock, camera, input, settings, cursor, and UI hook dispatch in one fast script.
	const FString DispatchJson = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"DISPATCH-1\",\"kind\":\"Assert\",\"steps\":["
	    "{\"op\":\"open_settings_modal\"},"
	    "{\"op\":\"ui_select_settings_tab\",\"tab\":\"Controls\"},"
	    "{\"op\":\"ui_scroll_controls_end\"},"
	    "{\"op\":\"ui_close_settings\"},"
	    "{\"op\":\"start_session\"},"
	    "{\"op\":\"open_pause_menu\"},"
	    "{\"op\":\"open_settings_modal\"},"
	    "{\"op\":\"ui_close_settings\"},"
	    "{\"op\":\"close_pause_menu\"},"
	    "{\"op\":\"toggle_hud\"},"
	    "{\"op\":\"assert_state\",\"target\":\"hud_hidden\",\"flag\":true},"
	    "{\"op\":\"toggle_hud\"},"
	    "{\"op\":\"assert_state\",\"target\":\"hud_hidden\",\"flag\":false},"
	    "{\"op\":\"force_clock\",\"year\":2,\"season\":1,\"day\":3,\"tickInDay\":21600,\"flag\":false},"
	    "{\"op\":\"force_weather\",\"speed\":2,\"flag\":true},"
	    "{\"op\":\"force_weather\",\"speed\":0,\"flag\":false},"
	    "{\"op\":\"advance_ticks\",\"ticks\":10},"
	    "{\"op\":\"toggle_pause\"},"
	    "{\"op\":\"assert_state\",\"target\":\"paused\",\"flag\":true},"
	    "{\"op\":\"toggle_pause\"},"
	    "{\"op\":\"pass_time\",\"speed\":0,\"customHours\":2},"
	    "{\"op\":\"set_camera_pose\",\"x\":-15000,\"y\":-1000,\"z\":500,\"yaw\":15,\"pitch\":-5},"
	    "{\"op\":\"inject_key\",\"forward\":1,\"right\":0,\"up\":0,\"flag\":false,\"alt\":false},"
	    "{\"op\":\"inject_look\",\"x\":10,\"y\":-2},"
	    "{\"op\":\"inject_wheel\",\"wheel\":1},"
	    "{\"op\":\"interact_door\"},"
	    "{\"op\":\"home_reset\"},"
	    "{\"op\":\"return_home\"},"
	    "{\"op\":\"simulate_focus\",\"flag\":false},"
	    "{\"op\":\"simulate_focus\",\"flag\":true},"
	    "{\"op\":\"close_pause_menu\"},"
	    "{\"op\":\"ui_set_graphics_preset\",\"target\":\"Medium\",\"upscaler\":\"TSR\",\"renderScale\":85,"
	    "\"sharpness\":0.45},"
	    "{\"op\":\"set_camera_settings\",\"sensitivity\":1.4,\"invertLookY\":true,\"flightSpeed\":900},"
	    "{\"op\":\"set_resolution\",\"width\":1280,\"height\":720},"
	    "{\"op\":\"set_cursor_hidden\",\"flag\":false},"
	    "{\"op\":\"set_cursor_hidden\",\"flag\":true},"
	    "{\"op\":\"ui_show_cursor_preview\",\"cursor\":\"Default\",\"x\":400,\"y\":300},"
	    "{\"op\":\"assert_ui\",\"target\":\"cursor_preview\",\"flag\":true},"
	    "{\"op\":\"ui_set_control_preview_state\",\"controlType\":\"ActionButton\",\"state\":\"Hover\"},"
	    "{\"op\":\"ui_show_cursor_preview\",\"cursor\":\"Hide\"},"
	    "{\"op\":\"return_to_title\"}]}");

	TestTrue(TEXT("Dispatch script ran to completion"),
	         Rig.RunInlineScript(TempDir, TEXT("dispatch.json"), DispatchJson, 250));
	TestTrue(TEXT("Dispatch script passed all steps"), Rig.Hooks->DidScriptPass());
	TestEqual(TEXT("Session returned to TitleScreen"), static_cast<uint8>(Rig.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));
	TestEqual(TEXT("Clock forced year 2 preserved through pass_time"), Rig.TW->GetYear(), 2);

	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (TestNotNull(TEXT("Settings valid"), Settings))
	{
		TestTrue(TEXT("Camera sensitivity updated via set_camera_settings"),
		         FMath::IsNearlyEqual(Settings->GetMouseLookSensitivity(), 1.4f, 1e-2f));
		TestTrue(TEXT("InvertLookY updated via set_camera_settings"), Settings->IsInvertLookYEnabled());
		TestTrue(TEXT("BaseFlightSpeed updated via set_camera_settings"),
		         FMath::IsNearlyEqual(Settings->GetBaseFlightSpeedCmPerSec(), 900.0f, 1.0f));
	}

	// Verify ClearUiHookHandler causes assert_ui to fail cleanly rather than crash.
	Rig.Hooks->ClearUiHookHandler();
	const FString UnboundUiJson =
	    TEXT("{\"schemaVersion\":1,\"id\":\"UNBOUND-UI\",\"steps\":[{\"op\":\"assert_ui\",\"target\":\"hud_visible\","
	         "\"flag\":true}]}");
	TestTrue(TEXT("Unbound UI assert script completed"),
	         Rig.RunInlineScript(TempDir, TEXT("unbound_ui.json"), UnboundUiJson, 60));
	TestFalse(TEXT("assert_ui fails cleanly when UiHookHandler is cleared"), Rig.Hooks->DidScriptPass());
	UMurimUserSettings::ClearPlaytestIniOverrideForTest();
	if (GConfig)
	{
		GConfig->UnloadFile(DispatchSettingsIni);
	}

	return !HasAnyErrors();
}

// Exercises all DispatchAssertStep, DispatchVfxAssertStep, perf windows, and PT-14 / PT-15 telemetry & CSV outputs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimPlaytestHookAssertsVfxAndTelemetryTest,
                                 "MurimGame.Runtime.PlaytestHookAssertsVfxAndTelemetry", GMurimPlaytestHookTestFlags)

bool FMurimPlaytestHookAssertsVfxAndTelemetryTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	FPlaytestHookRig Rig;
	if (!TestTrue(TEXT("AssertsVfx rig ready"), Rig.IsReady()))
	{
		return false;
	}
	const FScopedTempDir TempDir(TEXT("HookAsserts"));
	FScopedCaptureArtifacts Artifacts;

	// Spawn shelter volume at D1 centroid, door, urban light, and all 8 outdoor Niagara components.
	AMurimInteriorShelterVolume* Shelter = Rig.World->SpawnActor<AMurimInteriorShelterVolume>();
	Shelter->ConfigureShelterBox(TEXT("AssertShelter"), FVector(-16750.0, -6000.0, 400.0), FVector(500.0, 500.0, 300.0),
	                             1.0f);

	AMurimDoorActor* Door = Rig.World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec DoorSpec;
	DoorSpec.DoorId = TEXT("AssertDoor_01");
	DoorSpec.BuildingId = TEXT("AssertBld");
	DoorSpec.Variant = EMurimDoorVariant::SingleHinged;
	DoorSpec.LocationCm = FVector(-16250.0, -6000.0, 200.0);
	Door->InitializeFromSpec(DoorSpec);
	if (UMurimDoorRegistrySubsystem* DoorReg = Rig.World->GetSubsystem<UMurimDoorRegistrySubsystem>())
	{
		DoorReg->RegisterDoor(Door);
	}

	APointLight* UrbanLight = Rig.World->SpawnActor<APointLight>(FVector(-16750.0, -6000.0, 600.0), FRotator::ZeroRotator);
	UrbanLight->Tags.Add(MurimSceneTags::UrbanLight);

	SpawnTaggedVfx(Rig.World, MurimSceneTags::ValleyMistVfx, TEXT("AssertMist"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::RainVfx, TEXT("AssertRain"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::SnowVfx, TEXT("AssertSnow"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::AutumnLeavesVfx, TEXT("AssertLeaves"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::BlossomPetalsVfx, TEXT("AssertPetals"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::SunlitMotesVfx, TEXT("AssertMotes"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::FirefliesVfx, TEXT("AssertFireflies"));
	SpawnTaggedVfx(Rig.World, MurimSceneTags::WindGustVfx, TEXT("AssertGust"));

	Rig.TW->ResolveWorldBindings();

	// Apply High preset with 100% scale so assert_graphics_state matches both settings and engine scalability.
	const FString AssertGfxIni = TempDir.File(TEXT("assert_gfx.ini"));
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
		DG.GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
		DG.UpscalerMode = EMurimUpscalerMode::TSR;
		DG.RenderScalePct = 100.0f;
		DG.UpscalerSharpness = 0.35f;
		Settings->ApplyDisplayAndGraphicsSettings(DG, AssertGfxIni);
	}

	const FString Pt14Out = Artifacts.TrackFile(TEXT("unit_pt14_telemetry.json"));
	const FString Pt15Out = Artifacts.TrackFile(TEXT("unit_pt15_telemetry.json"));
	const FString Pt15Csv = Artifacts.TrackFile(TEXT("PT-15-perf.csv"));

	const FString PassScript = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"ASSERTS-PASS\",\"kind\":\"Assert\",\"steps\":["
	    "{\"op\":\"start_session\"},"
	    "{\"op\":\"perf_window_begin\",\"target\":\"win_clear\"},"
	    "{\"op\":\"set_camera_pose\",\"x\":-16750,\"y\":-6000,\"z\":400,\"yaw\":0,\"pitch\":0},"
	    "{\"op\":\"force_clock\",\"year\":1,\"season\":0,\"day\":2,\"tickInDay\":21600,\"flag\":false},"
	    "{\"op\":\"force_weather\",\"speed\":0,\"flag\":true},"
	    "{\"op\":\"wait_frames\",\"frames\":3},"
	    "{\"op\":\"assert_state\",\"target\":\"within_bounds\",\"flag\":true},"
	    "{\"op\":\"assert_state\",\"target\":\"sheltered\",\"flag\":true},"
	    "{\"op\":\"assert_state\",\"target\":\"district\",\"speed\":0},"
	    "{\"op\":\"assert_state\",\"target\":\"door_open\",\"output\":\"AssertDoor_01\",\"flag\":false},"
	    "{\"op\":\"assert_state\",\"target\":\"door_fully_open\",\"output\":\"AssertDoor_01\",\"flag\":false},"
	    "{\"op\":\"assert_state\",\"target\":\"shadow_urban_lights\"},"
	    "{\"op\":\"assert_state\",\"target\":\"bounds_x\",\"minValue\":-16850,\"maxValue\":-16650},"
	    "{\"op\":\"assert_state\",\"target\":\"bounds_y\",\"minValue\":-6100,\"maxValue\":-5900},"
	    "{\"op\":\"assert_state\",\"target\":\"bounds_z\",\"minValue\":300,\"maxValue\":500},"
	    "{\"op\":\"assert_state\",\"target\":\"pos_z\",\"minValue\":300,\"maxValue\":500},"
	    "{\"op\":\"assert_state\",\"target\":\"puddle_fill\",\"minValue\":0,\"maxValue\":1},"
	    "{\"op\":\"assert_state\",\"target\":\"rain_intensity\",\"minValue\":0,\"maxValue\":0.01},"
	    "{\"op\":\"assert_state\",\"target\":\"snow_cover\",\"minValue\":0,\"maxValue\":0.01},"
	    "{\"op\":\"assert_state\",\"target\":\"frost_level\",\"minValue\":0,\"maxValue\":0.01},"
	    "{\"op\":\"assert_state\",\"target\":\"morning_mist_weight\",\"minValue\":0,\"maxValue\":1},"
	    "{\"op\":\"assert_state\",\"target\":\"sunbeam_intensity\",\"minValue\":0,\"maxValue\":1},"
	    "{\"op\":\"assert_state\",\"target\":\"urban_light_weight\",\"minValue\":0,\"maxValue\":0.01},"
	    "{\"op\":\"assert_graphics_state\",\"target\":\"High\",\"upscaler\":\"TSR\",\"renderScale\":100,"
	    "\"sharpness\":0.35,\"expectedEffectivePreset\":\"High\"},"
	    "{\"op\":\"assert_vfx_states\",\"target\":\"vfx_spring_clear\",\"blossomPetal\":-2.0,\"sunlitMote\":-2.0,"
	    "\"firefly\":0.0,\"valleyMist\":0.0,\"rain\":0.0,\"snow\":0.0,\"autumnLeaves\":0.0,\"tolerance\":0.05},"
	    "{\"op\":\"perf_window_end\"},"
	    "{\"op\":\"begin_perf_window\",\"target\":\"win_rain\"},"
	    "{\"op\":\"force_weather\",\"speed\":2,\"flag\":true},"
	    "{\"op\":\"wait_frames\",\"frames\":3},"
	    "{\"op\":\"end_perf_window\"},"
	    "{\"op\":\"sample_telemetry\",\"target\":\"PT-14\",\"output\":\"unit_pt14_telemetry.json\"},"
	    "{\"op\":\"sample_telemetry\",\"target\":\"PT-15\",\"output\":\"unit_pt15_telemetry.json\"}]}");

	TestTrue(TEXT("Asserts + VFX + telemetry script finished"),
	         Rig.RunInlineScript(TempDir, TEXT("asserts_pass.json"), PassScript, 200));
	TestTrue(TEXT("All assertions, VFX states, and graphics checks passed"), Rig.Hooks->DidScriptPass());

	FString Pt14Json, Pt15Json, CsvText;
	TestTrue(TEXT("PT-14 telemetry file written"), FFileHelper::LoadFileToString(Pt14Json, *Pt14Out));
	TestTrue(TEXT("PT-14 telemetry includes windSwayTelemetryAvailable"),
	         Pt14Json.Contains(TEXT("\"windSwayTelemetryAvailable\"")));
	TestTrue(TEXT("PT-15 telemetry file written"), FFileHelper::LoadFileToString(Pt15Json, *Pt15Out));
	TestTrue(TEXT("PT-15 telemetry includes recorded windows"),
	         Pt15Json.Contains(TEXT("\"win_clear\"")) && Pt15Json.Contains(TEXT("\"win_rain\"")));
	TestTrue(TEXT("PT-15 CSV file written"), FFileHelper::LoadFileToString(CsvText, *Pt15Csv));
	TestTrue(TEXT("PT-15 CSV header includes totalReportedAssetResidencyMiB"),
	         CsvText.Contains(TEXT("totalReportedAssetResidencyMiB")));
	TestFalse(TEXT("PT-15 telemetry contains no /Users/ PII"), Pt15Json.Contains(TEXT("/Users/")));

	const UMurimPlaytestHookSubsystem::FMurimPerfSummary Perf = Rig.Hooks->BuildPerfSummaryForTest();
	TestTrue(TEXT("Perf summary recorded sampled frames"), Perf.FrameCount > 0 && Perf.ValidFrameSampleCount > 0);
	TestTrue(TEXT("Perf summary P95FrameMs > 0"), Perf.P95FrameMs > 0.0);

	// Zero-window PT-15 aggregate fallback telemetry path.
	const FString EmptyWindowsScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"PT-15\",\"steps\":[{\"op\":\"wait_frames\",\"frames\":1}]}");
	TestTrue(TEXT("Zero-window script ran"),
	         Rig.RunInlineScript(TempDir, TEXT("pt15_agg.json"), EmptyWindowsScript, 60));
	const FString AggJson = Rig.Hooks->BuildSanitizedTelemetryJson(TEXT("PT-15"));
	TestTrue(TEXT("Zero-window PT-15 telemetry emits aggregate window"), AggJson.Contains(TEXT("\"aggregate\"")));

	// Negative assertion branches: unknown assert target, VFX mismatch, graphics preset mismatch.
	const FString FailScript = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"ASSERTS-FAIL\",\"steps\":["
	    "{\"op\":\"assert_state\",\"target\":\"unknown_metric_xyz\"},"
	    "{\"op\":\"assert_vfx_states\",\"target\":\"vfx_bad\",\"rain\":0.99,\"tolerance\":0.01},"
	    "{\"op\":\"assert_graphics_state\",\"target\":\"Cinematic\",\"expectedEffectivePreset\":\"Cinematic\"}]}");
	TestTrue(TEXT("Negative asserts script finished"),
	         Rig.RunInlineScript(TempDir, TEXT("asserts_fail.json"), FailScript, 60));
	TestFalse(TEXT("Negative asserts script failed as expected"), Rig.Hooks->DidScriptPass());

	if (GConfig)
	{
		GConfig->UnloadFile(AssertGfxIni);
	}
	return !HasAnyErrors();
}

// Exercises probe_subject, sample_contact, audit_coverage, follow_route, measure_air guard, scale_figure, shadow_staff,
// show_layer (all diagnostic layers), and Capture-mode determinism initialization.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimPlaytestHookEvidenceAndDiagnosticsTest,
                                 "MurimGame.Runtime.PlaytestHookEvidenceAndDiagnostics", GMurimPlaytestHookTestFlags)

bool FMurimPlaytestHookEvidenceAndDiagnosticsTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	FPlaytestHookRig Rig;
	if (!TestTrue(TEXT("EvidenceAndDiagnostics rig ready"), Rig.IsReady()))
	{
		return false;
	}
	const FScopedTempDir TempDir(TEXT("HookEvidence"));
	FScopedCaptureArtifacts Artifacts;

	// Floor slab at Z=200 (top face at Z=200) and an occluding wall for obstructed probe_subject.
	SpawnSolidBox(Rig.World, FVector(0.0, 0.0, 150.0), FVector(2000.0, 2000.0, 50.0));
	SpawnSolidBox(Rig.World, FVector(1000.0, 0.0, 350.0), FVector(30.0, 400.0, 300.0));

	const FString ClearProbeFile = Artifacts.TrackFile(TEXT("unit_probe_clear.json"));
	const FString BlockedProbeFile = Artifacts.TrackFile(TEXT("unit_probe_blocked.json"));
	const FString ContactHitFile = Artifacts.TrackFile(TEXT("unit_contact_hit.json"));
	const FString ContactMissFile = Artifacts.TrackFile(TEXT("unit_contact_miss.json"));
	const FString CoverageFile = Artifacts.TrackFile(TEXT("unit_coverage.json"));
	const FString RouteTraceFile = Artifacts.TrackFile(TEXT("unit_route_keepfacing.json"));
	const FString ClipFile = Artifacts.TrackFile(TEXT("unit_diag_clip.clip.json"));
	Artifacts.TrackDir(TEXT("unit_diag_clip_frames"));

	const FString EvidenceScript = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"EVIDENCE-1\",\"kind\":\"Assert\",\"steps\":["
	    "{\"op\":\"start_session\"},"
	    "{\"op\":\"set_camera_pose\",\"x\":0,\"y\":0,\"z\":350,\"yaw\":0,\"pitch\":0},"
	    "{\"op\":\"probe_subject\",\"subjectId\":\"SUBJ_CLEAR\",\"x\":400,\"y\":0,\"z\":200,"
	    "\"output\":\"unit_probe_clear.json\"},"
	    "{\"op\":\"probe_subject\",\"subjectId\":\"SUBJ_BLOCKED\",\"x\":1500,\"y\":0,\"z\":200,"
	    "\"output\":\"unit_probe_blocked.json\"},"
	    "{\"op\":\"sample_contact\",\"subjectId\":\"CONTACT_HIT\",\"x\":300,\"y\":0,\"z\":200,"
	    "\"output\":\"unit_contact_hit.json\"},"
	    "{\"op\":\"sample_contact\",\"subjectId\":\"CONTACT_MISS\",\"x\":9000,\"y\":9000,\"z\":200,"
	    "\"output\":\"unit_contact_miss.json\"},"
	    "{\"op\":\"audit_coverage\",\"output\":\"unit_coverage.json\"},"
	    "{\"op\":\"record_begin\",\"clipStem\":\"unit_diag_clip\",\"fps\":30,\"maxFrames\":60},"
	    "{\"op\":\"follow_route\",\"routeId\":\"R_KEEPFACE\",\"flag\":true,\"stepSpeedCmPerSec\":900,"
	    "\"waypointsCm\":[[200,0,350]],\"output\":\"unit_route_keepfacing.json\"},"
	    "{\"op\":\"record_end\",\"output\":\"unit_diag_clip.clip.json\"},"
	    "{\"op\":\"scale_figure\",\"x\":200,\"y\":100,\"z\":250,\"yaw\":45,\"flag\":true},"
	    "{\"op\":\"scale_figure\",\"flag\":false}]}");

	TestTrue(TEXT("Evidence script completed"),
	         Rig.RunInlineScript(TempDir, TEXT("evidence.json"), EvidenceScript, 250));
	TestTrue(TEXT("Evidence script passed"), Rig.Hooks->DidScriptPass());

	FString ClearJson, BlockedJson, HitJson, MissJson, CovJson, RouteJson, ClipJson;
	TestTrue(TEXT("Clear probe JSON written"),
	         FFileHelper::LoadFileToString(ClearJson, *ClearProbeFile) && ClearJson.Contains(TEXT("\"obstructed\": false")));
	TestTrue(TEXT("Blocked probe JSON written"), FFileHelper::LoadFileToString(BlockedJson, *BlockedProbeFile) &&
	                                                 BlockedJson.Contains(TEXT("\"obstructed\": true")));
	TestTrue(TEXT("Contact hit JSON reports hasContact=true"),
	         FFileHelper::LoadFileToString(HitJson, *ContactHitFile) && HitJson.Contains(TEXT("\"hasContact\": true")));
	TestTrue(TEXT("Contact miss JSON reports hasContact=false"),
	         FFileHelper::LoadFileToString(MissJson, *ContactMissFile) &&
	             MissJson.Contains(TEXT("\"hasContact\": false")));
	TestTrue(TEXT("Coverage audit JSON contains 4 entries"),
	         FFileHelper::LoadFileToString(CovJson, *CoverageFile) && CovJson.Contains(TEXT("\"entryCount\": 4")));
	TestTrue(TEXT("Keep-facing route trace completed"),
	         FFileHelper::LoadFileToString(RouteJson, *RouteTraceFile) && RouteJson.Contains(TEXT("\"completed\": true")));
	TestTrue(TEXT("Clip receipt JSON written"), FFileHelper::LoadFileToString(ClipJson, *ClipFile));

	// Verify scale_figure actually spawns 4 AStaticMeshActors when active and clears them when flag=false.
	auto CountStaticMeshActors = [&Rig]() -> int32
	{
		int32 Count = 0;
		for (TActorIterator<AStaticMeshActor> It(Rig.World); It; ++It)
		{
			++Count;
		}
		return Count;
	};
	const int32 BaseMeshActors = CountStaticMeshActors();
	TestTrue(TEXT("Place scale figure script completed"),
	         Rig.RunInlineScript(TempDir, TEXT("sf_on.json"),
	                             TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"scale_figure\",\"x\":100,\"y\":0,"
	                                  "\"z\":220,\"yaw\":0,\"flag\":true}]}"),
	                             60));
	TestEqual(TEXT("scale_figure spawned 4 body parts"), CountStaticMeshActors() - BaseMeshActors, 4);
	TestTrue(TEXT("Clear scale figure script completed"),
	         Rig.RunInlineScript(TempDir, TEXT("sf_off.json"),
	                             TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"scale_figure\",\"flag\":false}]}"),
	                             60));
	TestEqual(TEXT("scale_figure cleared all 4 parts"), CountStaticMeshActors(), BaseMeshActors);

	// shadow_staff: invalid lift (5) rejected, valid lift (0 & 10) places staff when asset exists, flag=false clears.
	TestTrue(TEXT("Invalid shadow_staff lift script ran"),
	         Rig.RunInlineScript(TempDir, TEXT("staff_bad.json"),
	                             TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"shadow_staff\",\"x\":100,\"y\":0,"
	                                  "\"z\":200,\"speed\":5,\"flag\":true}]}"),
	                             60));
	TestFalse(TEXT("shadow_staff rejects unsupported lift 5 cm"), Rig.Hooks->DidScriptPass());

	const bool bHasStaffAsset =
	    FPackageName::DoesPackageExist(TEXT("/Game/Shuangjin/Meshes/Furniture/SM_Staff_On_Floor"));
	if (bHasStaffAsset)
	{
		TestTrue(TEXT("Valid shadow_staff lift 10 cm script ran"),
		         Rig.RunInlineScript(TempDir, TEXT("staff_ok.json"),
		                             TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"shadow_staff\",\"x\":100,"
		                                  "\"y\":0,\"z\":200,\"yaw\":30,\"speed\":10,\"flag\":true}]}"),
		                             60));
		TestTrue(TEXT("shadow_staff placement succeeded"), Rig.Hooks->DidScriptPass());
		TestEqual(TEXT("shadow_staff spawned 1 mesh actor"), CountStaticMeshActors() - BaseMeshActors, 1);
	}
	TestTrue(TEXT("shadow_staff clear script ran"),
	         Rig.RunInlineScript(TempDir, TEXT("staff_clear.json"),
	                             TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"shadow_staff\",\"flag\":false}]}"),
	                             60));
	TestTrue(TEXT("shadow_staff clear succeeded"), Rig.Hooks->DidScriptPass());
	TestEqual(TEXT("shadow_staff cleared cleanly"), CountStaticMeshActors(), BaseMeshActors);

	// measure_air guard branch (non-Shuangjin unseeded world fails gracefully without GPU capture) + empty follow_route.
	const FString GuardScript = TEXT(
	    "{\"schemaVersion\":1,\"steps\":["
	    "{\"op\":\"measure_air\",\"output\":\"bad_air.json\"},"
	    "{\"op\":\"follow_route\",\"routeId\":\"EMPTY_R\",\"waypointsCm\":[]}]}");
	TestTrue(TEXT("measure_air guard + empty follow_route script ran"),
	         Rig.RunInlineScript(TempDir, TEXT("guards.json"), GuardScript, 60));
	TestFalse(TEXT("measure_air guard & empty follow_route recorded failure"), Rig.Hooks->DidScriptPass());

	// ShowDiagnosticLayer: test all diagnostic layers with a scoped GameViewportClient (no World->Tick while bound).
	UNiagaraComponent* RainComp = SpawnTaggedVfx(Rig.World, MurimSceneTags::RainVfx, TEXT("DiagRain"));
	APointLight* DiagLamp = Rig.World->SpawnActor<APointLight>(FVector(0.0, 0.0, 500.0), FRotator::ZeroRotator);
	DiagLamp->Tags.Add(MurimSceneTags::UrbanLight);
	DiagLamp->GetLightComponent()->SetIntensity(800.0f);
	Rig.TW->ResolveWorldBindings();
	Rig.GM->StartNewSession();
	{
		FScopedTempViewportClient TempVp;
		UGameViewportClient* Vp = TempVp.Active();
		if (TestNotNull(TEXT("Scoped GameViewportClient active for show_layer"), Vp))
		{
			const FString LayersOffJson = TEXT(
			    "{\"schemaVersion\":1,\"steps\":["
			    "{\"op\":\"show_layer\",\"target\":\"sun_and_moon\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"bloom\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"urban_lights\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"lamp_emission\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"lamp_spill\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"force_lamps\",\"flag\":true},"
			    "{\"op\":\"show_layer\",\"target\":\"engine_messages\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"weather_sprites\",\"flag\":false}]}");
			TestTrue(TEXT("Diagnostic layers OFF script completed"),
			         Rig.RunInlineScript(TempDir, TEXT("layers_off.json"), LayersOffJson, 80, false));
			TestTrue(TEXT("All 8 non-fog diagnostic layers accepted"), Rig.Hooks->DidScriptPass());
			TestFalse(TEXT("sun_and_moon show flag cleared"), static_cast<bool>(Vp->EngineShowFlags.DirectionalLights));
			TestFalse(TEXT("bloom show flag cleared"), static_cast<bool>(Vp->EngineShowFlags.Bloom));
			TestFalse(TEXT("urban_lights point lights cleared"), static_cast<bool>(Vp->EngineShowFlags.PointLights));
			TestFalse(TEXT("engine_messages disabled"), GAreScreenMessagesEnabled);
			TestTrue(TEXT("weather_sprites hid RainVfx"), static_cast<bool>(RainComp->bHiddenInGame));

			const FString LayersOnJson = TEXT(
			    "{\"schemaVersion\":1,\"steps\":["
			    "{\"op\":\"show_layer\",\"target\":\"sun_and_moon\",\"flag\":true},"
			    "{\"op\":\"show_layer\",\"target\":\"bloom\",\"flag\":true},"
			    "{\"op\":\"show_layer\",\"target\":\"urban_lights\",\"flag\":true},"
			    "{\"op\":\"show_layer\",\"target\":\"force_lamps\",\"flag\":false},"
			    "{\"op\":\"show_layer\",\"target\":\"engine_messages\",\"flag\":true},"
			    "{\"op\":\"show_layer\",\"target\":\"weather_sprites\",\"flag\":true}]}");
			TestTrue(TEXT("Diagnostic layers ON script completed"),
			         Rig.RunInlineScript(TempDir, TEXT("layers_on.json"), LayersOnJson, 80, false));
			TestTrue(TEXT("Restoring diagnostic layers passed"), Rig.Hooks->DidScriptPass());
			TestTrue(TEXT("sun_and_moon show flag restored"), static_cast<bool>(Vp->EngineShowFlags.DirectionalLights));
			TestTrue(TEXT("bloom show flag restored"), static_cast<bool>(Vp->EngineShowFlags.Bloom));
			TestTrue(TEXT("urban_lights point lights restored"), static_cast<bool>(Vp->EngineShowFlags.PointLights));
			TestTrue(TEXT("engine_messages restored"), GAreScreenMessagesEnabled);
			TestFalse(TEXT("weather_sprites unhid RainVfx"), static_cast<bool>(RainComp->bHiddenInGame));

			// Guard fog layer on ViewExtensions availability so LoadPlaytestScriptFromFile never emits LogError.
			if (GEngine && GEngine->ViewExtensions.IsValid())
			{
				const FString FogJson = TEXT(
				    "{\"schemaVersion\":1,\"steps\":["
				    "{\"op\":\"show_layer\",\"target\":\"fog\",\"flag\":false},"
				    "{\"op\":\"show_layer\",\"target\":\"fog\",\"flag\":true}]}");
				TestTrue(TEXT("fog diagnostic layer script completed"),
				         Rig.RunInlineScript(TempDir, TEXT("layer_fog.json"), FogJson, 80, false));
				TestTrue(TEXT("fog diagnostic layer toggled cleanly"), Rig.Hooks->DidScriptPass());
			}

			// Unknown diagnostic layer rejected.
			const FString UnknownLayerJson =
			    TEXT("{\"schemaVersion\":1,\"steps\":[{\"op\":\"show_layer\",\"target\":\"invalid_layer\",\"flag\":false}]}");
			TestTrue(TEXT("Unknown layer script completed"),
			         Rig.RunInlineScript(TempDir, TEXT("layer_bad.json"), UnknownLayerJson, 60, false));
			TestFalse(TEXT("Unknown diagnostic layer failed cleanly"), Rig.Hooks->DidScriptPass());
		}
	}

	// Capture-kind script initializes deterministic capture state & Epic preset enforcement (isolated & restored).
	UMurimUserSettings::SetPlaytestIniOverrideForTest(TempDir.File(TEXT("capture_isolated.ini")));
	const FString CaptureKindJson = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"CAP-DET\",\"kind\":\"Capture\",\"steps\":["
	    "{\"op\":\"start_session\"},{\"op\":\"wait_frames\",\"frames\":2}]}");
	TestTrue(TEXT("Capture-kind determinism script completed"),
	         Rig.RunInlineScript(TempDir, TEXT("cap_det.json"), CaptureKindJson, 80));
	TestTrue(TEXT("Capture-kind determinism script passed"), Rig.Hooks->DidScriptPass());
	UMurimUserSettings::ClearPlaytestIniOverrideForTest();

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
