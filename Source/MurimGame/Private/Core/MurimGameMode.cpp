#include "Core/MurimGameMode.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "Engine/AssetManager.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LevelStreaming.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericPlatformMisc.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "MurimGameModule.h"
#include "PipelineStateCache.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Settings/MurimUserSettings.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUISubsystem.h"
#include "UObject/Package.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
#if !UE_BUILD_SHIPPING
bool GForceDetailLoadFailureForTest = false;
#endif

bool HasPendingStartupPipelines()
{
	return PipelineStateCache::NumActivePrecacheRequests() > 0;
}

void ResumeBootGcIfPaused()
{
	MurimBootGc::ReleasePause();
}

void FlushDeferredUserSettings()
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->FlushDeferredConfigSave();
	}
}
} // namespace

AMurimGameMode::AMurimGameMode()
{
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AMurimPlayerController::StaticClass();
}

void AMurimGameMode::BeginPlay()
{
	Super::BeginPlay();

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->ValidateAndApplyOnLaunch();
	}

	ReturnToTitle();
	BeginPipelineHold();
}

void AMurimGameMode::BeginPipelineHold()
{
	UWorld* World = GetWorld();
	const UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	UMurimTitleScreenWidget* Title = UI ? UI->GetTitleScreenWidget() : nullptr;
	if (!Title || !FApp::CanEverRender() || !FSlateApplication::IsInitialized() ||
	    !PipelineStateCache::IsPSOPrecachingEnabled())
	{
		ResumeBootGcIfPaused();
		BeginDeferredPostTitleBoot();
		return;
	}
	if (!HasPendingStartupPipelines())
	{
		Title->SetLoadingCover(false, false);
		UE_LOG(LogMurimGame, Display, TEXT("Launch cover lifted after 0.0 s with 0 pipelines still to compile"));
		if (!DeferredPostTitleTicker.IsValid())
		{
			// Keep boot GC paused and defer Detail/Hero/Font/Shelter preload until Frame 0 has rendered and presented.
			DeferredPostTitleTicksRemaining = WarmDeferredPostTitleDelayTicks;
			DeferredPostTitleTicker = FTSTicker::GetCoreTicker().AddTicker(
			    FTickerDelegate::CreateUObject(this, &AMurimGameMode::HandleDeferredPostTitleTick));
		}
		return;
	}
	CoveredTitle = Title;
	CoveredFrames = 0;
	SettledFrames = 0;
	PipelineHoldStartSec = FPlatformTime::Seconds();
	Title->SetLoadingCover(true, true);
	// The ticker first runs once a frame is up, so the cover is on screen before the wait starts.
	PipelineHoldTicker = FTSTicker::GetCoreTicker().AddTicker(
	    FTickerDelegate::CreateUObject(this, &AMurimGameMode::ContinuePipelineHold));
}

bool AMurimGameMode::IsPipelineHoldOver() const
{
	return IsEngineExitRequested() || FPlatformTime::Seconds() - PipelineHoldStartSec >= MaxPipelineHoldSec;
}

bool AMurimGameMode::WaitForPipelines() const
{
	bool bHadActive = false;
	double LastSlateTickSec = FPlatformTime::Seconds();
	// No 3D scene is drawn during the wait, so PSO precache workers get the machine. Pump OS messages every 1 ms.
	while (HasPendingStartupPipelines() && !IsPipelineHoldOver())
	{
		bHadActive = true;
		FSlateApplication::Get().PumpMessages();
		const double NowSec = FPlatformTime::Seconds();
		if (NowSec - LastSlateTickSec >= 0.1)
		{
			FSlateApplication::Get().Tick();
			LastSlateTickSec = NowSec;
		}
		FPlatformProcess::Sleep(0.001f);
	}
	return bHadActive;
}

bool AMurimGameMode::ContinuePipelineHold(float DeltaSeconds)
{
	const bool bWaited = WaitForPipelines();
	++CoveredFrames;
	if (bWaited || HasPendingStartupPipelines())
	{
		SettledFrames = 0;
	}
	else
	{
		++SettledFrames;
	}
	if (!IsPipelineHoldOver() &&
	    (CoveredFrames < ColdCoveredWarmupFrames || SettledFrames < ColdRequiredSettledFrames))
	{
		return true;
	}
	LiftLoadingCover();
	return false;
}

void AMurimGameMode::BeginDeferredPostTitleBoot()
{
	BeginDetailSublevelStream();
	BeginHeroAsyncPreload();
	BeginDisplayFontAsyncPreload();
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->BeginAsyncShelterGridPreload();
		}
	}
}

bool AMurimGameMode::HandleDeferredPostTitleTick(float DeltaSeconds)
{
	if (DeferredPostTitleTicksRemaining > 1)
	{
		--DeferredPostTitleTicksRemaining;
		return true;
	}
	DeferredPostTitleTicksRemaining = 0;
	DeferredPostTitleTicker.Reset();
	ResumeBootGcIfPaused();
	BeginDeferredPostTitleBoot();
	return false;
}

void AMurimGameMode::LiftLoadingCover()
{
	if (UMurimTitleScreenWidget* Title = CoveredTitle.Get())
	{
		Title->SetLoadingCover(false, false);
	}
	CoveredTitle.Reset();
	PipelineHoldTicker.Reset();
	UE_LOG(LogMurimGame, Display, TEXT("Launch cover lifted after %.1f s with %u pipelines still to compile"),
	       FPlatformTime::Seconds() - PipelineHoldStartSec, PipelineStateCache::NumActivePrecacheRequests());
	ResumeBootGcIfPaused();
	BeginDeferredPostTitleBoot();
}

void AMurimGameMode::CancelPipelineHold()
{
	if (PipelineHoldTicker.IsValid())
	{
		FTSTicker::RemoveTicker(PipelineHoldTicker);
		PipelineHoldTicker.Reset();
	}
	if (DeferredPostTitleTicker.IsValid())
	{
		FTSTicker::RemoveTicker(DeferredPostTitleTicker);
		DeferredPostTitleTicker.Reset();
	}
	DeferredPostTitleTicksRemaining = 0;
	if (UMurimTitleScreenWidget* Title = CoveredTitle.Get())
	{
		Title->SetLoadingCover(false, false);
	}
	CoveredTitle.Reset();
	ResumeBootGcIfPaused();
}

namespace
{
void CollectCrossingsStreamingSublevels(const UWorld* World, TArray<ULevelStreaming*>& OutLevels)
{
	OutLevels.Reset();
	if (!World)
	{
		return;
	}
	const FString CrossingsPrefix = FString(MurimAssetPaths::CrossingsMap) + TEXT("_");
	const FString CrossingsShortPrefix = FPackageName::GetShortName(MurimAssetPaths::CrossingsMap) + TEXT("_");
	const FString DetailShortName = FPackageName::GetShortName(MurimAssetPaths::CrossingsDetailSublevel);
	for (ULevelStreaming* Streaming : World->GetStreamingLevels())
	{
		if (!Streaming)
		{
			continue;
		}
		const FString PkgName = UWorld::RemovePIEPrefix(Streaming->GetWorldAssetPackageName());
		const FString ShortName = FPackageName::GetShortName(PkgName);
		if (PkgName == MurimAssetPaths::CrossingsDetailSublevel || PkgName.StartsWith(CrossingsPrefix) ||
		    ShortName == DetailShortName || ShortName.StartsWith(CrossingsShortPrefix))
		{
			OutLevels.Add(Streaming);
		}
	}
}
} // namespace

void AMurimGameMode::BeginDetailSublevelStream()
{
	if (GIsAutomationTesting)
	{
		return;
	}
	TArray<ULevelStreaming*> Sublevels;
	CollectCrossingsStreamingSublevels(GetWorld(), Sublevels);
	for (ULevelStreaming* Streaming : Sublevels)
	{
		Streaming->SetShouldBeLoaded(true);
		Streaming->SetShouldBeVisible(true);
	}
}

bool AMurimGameMode::EnsureDetailSublevelLoaded(UWorld* World)
{
	if (!World)
	{
		return false;
	}
	const FString MapPackage = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
	const bool bRequiresDetail = (MapPackage == MurimAssetPaths::CrossingsMap);
#if !UE_BUILD_SHIPPING
	if (bRequiresDetail && GForceDetailLoadFailureForTest)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Forced Detail sublevel readiness failure for test on %s"), *MapPackage);
		return false;
	}
#endif
	TArray<ULevelStreaming*> Sublevels;
	CollectCrossingsStreamingSublevels(World, Sublevels);
	if (bRequiresDetail && Sublevels.IsEmpty())
	{
		UE_LOG(LogMurimGame, Error, TEXT("Cannot enter LiveCity: required Detail streaming sublevel missing from %s"),
		       *MapPackage);
		return false;
	}
	bool bNeedFlush = false;
	for (ULevelStreaming* Streaming : Sublevels)
	{
		if (!Streaming->IsLevelLoaded() || !Streaming->IsLevelVisible())
		{
			Streaming->SetShouldBeLoaded(true);
			Streaming->SetShouldBeVisible(true);
			bNeedFlush = true;
		}
	}
	if (bNeedFlush)
	{
		World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
	}
	for (const ULevelStreaming* Streaming : Sublevels)
	{
		if (!Streaming->IsLevelLoaded() || !Streaming->IsLevelVisible())
		{
			UE_LOG(LogMurimGame, Error, TEXT("Detail streaming sublevel '%s' failed to become loaded and visible"),
			       *Streaming->GetWorldAssetPackageName());
			return false;
		}
	}
	return true;
}

#if !UE_BUILD_SHIPPING
void AMurimGameMode::SetForceDetailLoadFailureForTest(bool bForceFailure)
{
	GForceDetailLoadFailureForTest = bForceFailure;
}
#endif

void AMurimGameMode::BeginHeroAsyncPreload()
{
	if (GIsAutomationTesting || CachedHero.IsValid() || HeroPreloadHandle.IsValid() ||
	    ChoosePlayMode() != EMurimPlayMode::Hero || !UAssetManager::IsInitialized())
	{
		return;
	}
	TArray<FSoftObjectPath> AssetPaths;
	AMurimHeroCharacter::CollectPreloadAssetPaths(AssetPaths);
	if (AssetPaths.IsEmpty())
	{
		return;
	}
	HeroPreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
	    MoveTemp(AssetPaths), FStreamableDelegate::CreateUObject(this, &AMurimGameMode::OnHeroAsyncPreloadComplete),
	    FStreamableManager::DefaultAsyncLoadPriority);
	if (HeroPreloadHandle.IsValid() && HeroPreloadHandle->HasLoadCompleted())
	{
		OnHeroAsyncPreloadComplete();
	}
}

void AMurimGameMode::BeginDisplayFontAsyncPreload()
{
	if (GIsAutomationTesting || DisplayFontPreloadHandle.IsValid() || !UAssetManager::IsInitialized())
	{
		return;
	}
	const TCHAR* RawPaths[] = {
	    TEXT("/Game/UI/Fonts/MurimDisplay.MurimDisplay"),
	    TEXT("/Game/UI/Fonts/MurimDisplay_Face.MurimDisplay_Face"),
	};
	TArray<FSoftObjectPath> FontPaths;
	for (const TCHAR* RawPath : RawPaths)
	{
		const FString PackageName = FPackageName::ObjectPathToPackageName(FString(RawPath));
		if (!PackageName.IsEmpty() && FPackageName::DoesPackageExist(PackageName))
		{
			FontPaths.Emplace(RawPath);
		}
	}
	if (!FontPaths.IsEmpty())
	{
		DisplayFontPreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		    MoveTemp(FontPaths), FStreamableDelegate(), FStreamableManager::DefaultAsyncLoadPriority);
	}
}

void AMurimGameMode::OnHeroAsyncPreloadComplete()
{
	if (bFlushingHeroPreload || !HeroPreloadHandle.IsValid())
	{
		return;
	}
	TSharedPtr<FStreamableHandle> CompletedHandle = MoveTemp(HeroPreloadHandle);
	if (CachedHero.IsValid() || ChoosePlayMode() != EMurimPlayMode::Hero)
	{
		return;
	}
	const bool bStillAtTitle =
	    SessionState == EMurimGameSessionState::TitleScreen ||
	    (SessionState == EMurimGameSessionState::SettingsModal && SettingsCaller == EMurimModalCaller::TitleScreen);
	if (bStillAtTitle && EnsureHero())
	{
		ApplyPlayMode();
	}
}

void AMurimGameMode::FlushPendingBootPreloadsBeforeSession()
{
	if (DisplayFontPreloadHandle.IsValid())
	{
		TSharedPtr<FStreamableHandle> FontHandle = MoveTemp(DisplayFontPreloadHandle);
		if (FontHandle->IsLoadingInProgress())
		{
			FontHandle->WaitUntilComplete();
		}
	}
	if (HeroPreloadHandle.IsValid() && PlayMode != EMurimPlayMode::Hero)
	{
		// FStreamableHandle::CancelHandle() does not abort already-queued FAsyncLoadingThread2 requests;
		// draining and releasing at the Title -> LiveCity boundary prevents SK_HuaYan + 32 clips from
		// causing a 180+ ms AsyncLoading freeze mid-gameplay.
		TSharedPtr<FStreamableHandle> PinnedHandle = MoveTemp(HeroPreloadHandle);
		bFlushingHeroPreload = true;
		if (PinnedHandle->IsLoadingInProgress())
		{
			PinnedHandle->WaitUntilComplete();
		}
		PinnedHandle->ReleaseHandle();
		bFlushingHeroPreload = false;
	}
}

void AMurimGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	FTSTicker::RemoveTicker(PipelineHoldTicker);
	PipelineHoldTicker.Reset();
	FTSTicker::RemoveTicker(DeferredPostTitleTicker);
	DeferredPostTitleTicker.Reset();
	DeferredPostTitleTicksRemaining = 0;
	CoveredTitle.Reset();
	ResumeBootGcIfPaused();
	if (HeroPreloadHandle.IsValid())
	{
		HeroPreloadHandle->CancelHandle();
		HeroPreloadHandle.Reset();
	}
	if (DisplayFontPreloadHandle.IsValid())
	{
		DisplayFontPreloadHandle->CancelHandle();
		DisplayFontPreloadHandle.Reset();
	}
	FlushDeferredUserSettings();
	CachedGhostCamera.Reset();
	CachedHero.Reset();
	Super::EndPlay(EndPlayReason);
}

void AMurimGameMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);

	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(NewPlayer))
	{
		PC->SetGhostCamera(EnsureGhostCamera());
		PC->SetInputModeState(SessionState);
	}
}

AMurimGhostCamera* AMurimGameMode::EnsureGhostCamera()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}
	if (!CachedGhostCamera.IsValid())
	{
		for (TActorIterator<AMurimGhostCamera> It(World); It; ++It)
		{
			CachedGhostCamera = *It;
			break;
		}
		if (!CachedGhostCamera.IsValid())
		{
			FActorSpawnParameters SpawnParams;
			SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			CachedGhostCamera = World->SpawnActor<AMurimGhostCamera>(
			    AMurimGhostCamera::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		}
	}
	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
	{
		PC->SetGhostCamera(CachedGhostCamera.Get());
	}
	return CachedGhostCamera.Get();
}

AMurimHeroCharacter* AMurimGameMode::EnsureHero()
{
	UWorld* World = GetWorld();
	if (!CachedHero.IsValid() && World)
	{
		// Keep any pending streamable handle alive until SpawnActor attaches strong UPROPERTY references.
		TSharedPtr<FStreamableHandle> PinnedHandle = MoveTemp(HeroPreloadHandle);
		if (PinnedHandle.IsValid() && PinnedHandle->IsLoadingInProgress())
		{
			bFlushingHeroPreload = true;
			PinnedHandle->WaitUntilComplete();
			bFlushingHeroPreload = false;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		CachedHero = World->SpawnActor<AMurimHeroCharacter>(AMurimHeroCharacter::StaticClass(), FVector::ZeroVector,
		                                                   FRotator::ZeroRotator, SpawnParams);
	}
	return CachedHero.Get();
}

EMurimPlayMode AMurimGameMode::ChoosePlayMode() const
{
	if (RequestedPlayMode.IsSet())
	{
		return RequestedPlayMode.GetValue();
	}
#if !UE_BUILD_SHIPPING
	if (FParse::Param(FCommandLine::Get(), TEXT("MurimInspect")))
	{
		return EMurimPlayMode::Inspection;
	}
#endif
	const UWorld* World = GetWorld();
	return GetPlayModeForMap(World ? UWorld::RemovePIEPrefix(World->GetOutermost()->GetName()) : FString());
}

EMurimPlayMode AMurimGameMode::GetPlayModeForMap(const FString& MapPackage)
{
	// The hero belongs to the two-crossing city. The older maps have no ground checked for a body.
	return MapPackage == MurimAssetPaths::CrossingsMap ? EMurimPlayMode::Hero : EMurimPlayMode::Inspection;
}

bool AMurimGameMode::IsHeroActive() const
{
	return PlayMode == EMurimPlayMode::Hero && SessionState != EMurimGameSessionState::TitleScreen && CachedHero.IsValid();
}

void AMurimGameMode::SetPlayMode(EMurimPlayMode NewMode)
{
	RequestedPlayMode = NewMode;
	if (SessionState == EMurimGameSessionState::TitleScreen || NewMode == PlayMode)
	{
		return;
	}
	PlayMode = NewMode;
	if (NewMode == EMurimPlayMode::Hero && EnsureHero() && !bHeroPlaced)
	{
		ReturnHeroToStart();
	}
	ApplyPlayMode();
}

void AMurimGameMode::TogglePlayMode()
{
	SetPlayMode(PlayMode == EMurimPlayMode::Hero ? EMurimPlayMode::Inspection : EMurimPlayMode::Hero);
}

void AMurimGameMode::ReturnHeroToStart()
{
	if (AMurimHeroCharacter* Hero = CachedHero.Get())
	{
		const FMurimHeroMovementConfig& Config = Hero->GetHeroMovement()->GetHeroConfig();
		Hero->PlaceAt(FVector(Config.StartFeetCm.X, Config.StartFeetCm.Y, Config.StartFeetCm.Z), Config.StartYawDeg);
		bHeroPlaced = true;
	}
}

void AMurimGameMode::ApplyPlayMode()
{
	const bool bHero = IsHeroActive();
	AMurimHeroCharacter* Hero = CachedHero.Get();
	if (Hero)
	{
		Hero->SetActorHiddenInGame(!bHero);
		Hero->SetActorEnableCollision(bHero);
		Hero->SetSimulationPaused(!bHero || SessionState != EMurimGameSessionState::LiveCity);
	}
	if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		GhostCamera->SetActorEnableCollision(!bHero); // Parked and unseen, it would still stop a body or a lens
	}
	const UWorld* World = GetWorld();
	if (AMurimPlayerController* PC = World ? Cast<AMurimPlayerController>(World->GetFirstPlayerController()) : nullptr)
	{
		PC->SetControlledHero(bHero ? Hero : nullptr);
	}
}

bool AMurimGameMode::GetViewPose(FMurimViewPose& OutPose) const
{
	if (IsHeroActive())
	{
		const FMurimHeroCameraPose& View = CachedHero->GetHeroCamera()->GetPose();
		OutPose.LensCm = FVector(View.LensCm.X, View.LensCm.Y, View.LensCm.Z);
		OutPose.BodyCm = CachedHero->GetActorLocation();
		OutPose.YawDeg = View.YawDeg;
		OutPose.PitchDeg = View.PitchDeg;
		return true;
	}
	const AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get();
	if (!GhostCamera)
	{
		return false;
	}
	const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
	OutPose.LensCm = OutPose.BodyCm = FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
	OutPose.YawDeg = Pose.YawDeg;
	OutPose.PitchDeg = Pose.PitchDeg;
	return true;
}

namespace
{
uint64 ResolveForcedSeedOverride(const UGameInstance* GI)
{
#if !UE_BUILD_SHIPPING
	if (GI)
	{
		if (const UMurimPlaytestHookSubsystem* Hooks = GI->GetSubsystem<UMurimPlaytestHookSubsystem>())
		{
			if (Hooks->HasForcedSeed())
			{
				return Hooks->GetForcedSeed();
			}
		}
	}
#endif
	return 0;
}
} // namespace

void AMurimGameMode::StartNewSession()
{
	CancelPipelineHold();
	bQuitRequested = false;
	SettingsCaller = EMurimModalCaller::None;
	SetHudHidden(false);

	if (UWorld* World = GetWorld())
	{
		if (!EnsureDetailSublevelLoaded(World))
		{
			UE_LOG(LogMurimGame, Error, TEXT("Aborting StartNewSession: Detail sublevel is not ready."));
			ReturnToTitle();
			return;
		}
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->StartNewSession(ResolveForcedSeedOverride(GetGameInstance()));
		}
		if (UMurimCultivationSubsystem* Cultivation = World->GetSubsystem<UMurimCultivationSubsystem>())
		{
			Cultivation->StartNewSession();
		}
		if (auto* Navigation = World->GetSubsystem<UMurimResidentNavigationSubsystem>())
		{
			Navigation->ResetWalks();
		}
		if (UMurimDoorRegistrySubsystem* DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			DoorRegistry->ResetAllDoorsToClosed();
		}
	}

	double SavedBaseSpeed = 600.0;
	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		SavedBaseSpeed = Settings->GetCameraUserSettings().BaseFlightSpeedCmPerSec;
	}
	if (AMurimGhostCamera* GhostCamera = EnsureGhostCamera())
	{
		GhostCamera->SnapToHome(SavedBaseSpeed);
		GhostCamera->ResetCameraMotion();
	}
	bHeroPlaced = false; // A new session never finds her where the last one ended
	if (AMurimHeroCharacter* Hero = CachedHero.Get())
	{
		Hero->SetHealth(AMurimHeroCharacter::MaxHealth);
	}
	PlayMode = ChoosePlayMode();
	if (PlayMode == EMurimPlayMode::Hero && EnsureHero())
	{
		ReturnHeroToStart();
	}
	FlushPendingBootPreloadsBeforeSession();
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::ReturnToTitle()
{
	FlushDeferredUserSettings();
	bQuitRequested = false;
	SettingsCaller = EMurimModalCaller::None;
	PlayMode = EMurimPlayMode::Inspection; // Settings opened from the title keep the harbour view
	SetHudHidden(false);

	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->EnterTitleScreen();
		}
		if (auto* Navigation = World->GetSubsystem<UMurimResidentNavigationSubsystem>())
		{
			Navigation->ResetWalks();
		}
		if (UMurimDoorRegistrySubsystem* DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			DoorRegistry->ResetAllDoorsToClosed();
		}
	}
	if (AMurimGhostCamera* GhostCamera = EnsureGhostCamera())
	{
		GhostCamera->ResetCameraMotion();
		GhostCamera->SetTitleDriftMode(true, 0.0);
	}
	TransitionSessionState(EMurimGameSessionState::TitleScreen);
}

void AMurimGameMode::OpenPausedModal(EMurimGameSessionState ModalState)
{
	if (SessionState != EMurimGameSessionState::LiveCity)
	{
		return;
	}
	FlushDeferredUserSettings();
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->PauseForSystemMenu();
		}
	}
	if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		GhostCamera->ResetCameraMotion();
	}
	TransitionSessionState(ModalState);
}

void AMurimGameMode::ClosePausedModal(EMurimGameSessionState ExpectedState)
{
	if (SessionState != ExpectedState)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->RestoreFromSystemMenu();
		}
	}
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::OpenPauseMenu()
{
	OpenPausedModal(EMurimGameSessionState::PauseMenu);
}

void AMurimGameMode::ClosePauseMenu()
{
	ClosePausedModal(EMurimGameSessionState::PauseMenu);
}

void AMurimGameMode::OpenPassTimeModal()
{
	OpenPausedModal(EMurimGameSessionState::PassTimeModal);
}

void AMurimGameMode::ClosePassTimeModal()
{
	ClosePausedModal(EMurimGameSessionState::PassTimeModal);
}

void AMurimGameMode::RequestPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (SessionState != EMurimGameSessionState::PassTimeModal)
	{
		return;
	}
	if (PassTimeFadeRequestedDelegate.IsBound())
	{
		PassTimeFadeRequestedDelegate.Broadcast(Preset, CustomHours);
	}
	else
	{
		CommitPassTimeJump(Preset, CustomHours);
	}
}

void AMurimGameMode::CommitPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->ExecutePassTime(Preset, CustomHours);
			if (SessionState == EMurimGameSessionState::PassTimeModal)
			{
				TimeWeather->RestoreFromSystemMenu();
			}
		}
	}
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::OpenSettingsModal(EMurimModalCaller Caller)
{
	if (Caller == EMurimModalCaller::None)
	{
		Caller = (SessionState == EMurimGameSessionState::TitleScreen)
		    ? EMurimModalCaller::TitleScreen
		    : EMurimModalCaller::PauseMenu;
	}
	SettingsCaller = Caller;
	TransitionSessionState(EMurimGameSessionState::SettingsModal);
}

void AMurimGameMode::CloseSettingsModal()
{
	if (SessionState != EMurimGameSessionState::SettingsModal)
	{
		return;
	}
	const EMurimGameSessionState Target = (SettingsCaller == EMurimModalCaller::TitleScreen)
	    ? EMurimGameSessionState::TitleScreen
	    : EMurimGameSessionState::PauseMenu;
	SettingsCaller = EMurimModalCaller::None;
	TransitionSessionState(Target);
}

void AMurimGameMode::HandleEscapePressed()
{
	switch (SessionState)
	{
	case EMurimGameSessionState::LiveCity:
		OpenPauseMenu();
		break;
	case EMurimGameSessionState::PauseMenu:
		ClosePauseMenu();
		break;
	case EMurimGameSessionState::PassTimeModal:
		ClosePassTimeModal();
		break;
	case EMurimGameSessionState::SettingsModal:
		CloseSettingsModal();
		break;
	case EMurimGameSessionState::TitleScreen:
	default:
		break;
	}
}

void AMurimGameMode::HandlePassTimeTogglePressed()
{
	if (SessionState == EMurimGameSessionState::LiveCity)
	{
		OpenPassTimeModal();
	}
	else if (SessionState == EMurimGameSessionState::PassTimeModal)
	{
		ClosePassTimeModal();
	}
}

void AMurimGameMode::SetHudHidden(bool bInHidden)
{
	if (bHudHidden != bInHidden)
	{
		bHudHidden = bInHidden;
		HudVisibilityChangedDelegate.Broadcast(bHudHidden);
	}
}

void AMurimGameMode::ToggleHudVisibility()
{
	if (SessionState == EMurimGameSessionState::LiveCity)
	{
		SetHudHidden(!bHudHidden);
	}
}

void AMurimGameMode::RequestQuit()
{
	FlushDeferredUserSettings();
	bQuitRequested = true;
	QuitRequestedDelegate.Broadcast();

	if (GIsAutomationTesting)
	{
		return;
	}

	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (World && PC)
	{
		UKismetSystemLibrary::QuitGame(World, PC, EQuitPreference::Quit, false);
	}
	else
	{
		FPlatformMisc::RequestExit(false);
	}
}

void AMurimGameMode::TransitionSessionState(EMurimGameSessionState NewState)
{
	SessionState = NewState;
	ApplyPlayMode();
	if (UWorld* World = GetWorld())
	{
		if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
		{
			PC->SetInputModeState(NewState);
		}
	}
	SessionStateChangedDelegate.Broadcast(NewState);
}
