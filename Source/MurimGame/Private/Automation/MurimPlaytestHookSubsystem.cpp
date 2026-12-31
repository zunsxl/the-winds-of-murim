#include "Automation/MurimPlaytestHookSubsystem.h"

#if !UE_BUILD_SHIPPING
#include "Algo/Sort.h"
#include "Async/TaskGraphInterfaces.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimGhostCamera.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "Camera/MurimPlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/Border.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/ScrollBox.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/DirectionalLight.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMeshActor.h"
#include "Components/LightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "SceneManagement.h"
#include "SceneView.h"
#include "PipelineStateCache.h"
#include "ShaderCompiler.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "TextureResource.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "ImageUtils.h"
#include "Layout/ArrangedChildren.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/SecureHash.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraTypes.h"
#include "RHIGlobals.h"
#include "RHIStats.h"
#include "RenderTargetPool.h"
#include "RenderTimer.h"
#include "Rendering/NaniteStreamingManager.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentLook.h"
#include "RenderingThread.h"
#include "Scalability.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Settings/MurimUserSettings.h"
#include "Slate/SceneViewport.h"
#include "Slate/WidgetRenderer.h"
#include "StaticMeshResources.h"
#include "Stats/StatsData.h"
#include "Stats/StatsSystemTypes.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPassTimeModalWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimReticlePromptWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUISubsystem.h"
#include "UnrealClient.h"
#include "UObject/UObjectIterator.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SWindow.h"
#include "Algo/AllOf.h"
#include "Automation/MurimAtmosphereProbe.h"
#include "Automation/MurimMotionPngQueue.h"
#include "Automation/MurimPlaytestTelemetry.h"
#if WITH_EDITOR
#include "DistanceFieldAtlas.h"
#include "MeshCardBuild.h"
#include "StaticMeshCompiler.h"
#include "TextureCompiler.h"
#endif
#if PLATFORM_WINDOWS
#include "Windows/MinimalWindowsApi.h"
#include "Windows/WindowsHWrapper.h"
#include "Windows/AllowWindowsPlatformTypes.h"
#include <processthreadsapi.h>
#include "Windows/HideWindowsPlatformTypes.h"
#elif PLATFORM_UNIX
#include <time.h>
#endif
#include "ContentStreaming.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformProperties.h"
#include "Misc/App.h"
#include "RenderUtils.h"
#include "SceneViewExtension.h"
#include "Subsystems/WorldSubsystem.h"

namespace
{
struct FRtCpuTracker
{
	double LastSampleCpuSec = -1.0;
	double AccumulatedActiveCpuSec = 0.0;
	int32 SampledRtFrames = 0;
	bool bNextFrameSampled = false;

	void Reset()
	{
		LastSampleCpuSec = -1.0;
		AccumulatedActiveCpuSec = 0.0;
		SampledRtFrames = 0;
		bNextFrameSampled = false;
	}

	void MarkFrameSampledOnRT()
	{
		bNextFrameSampled = true;
	}

	void OnEndFrameRT();
};

struct FRtTrackerRegistration
{
	TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker;
	FDelegateHandle EndFrameHandle;
};

TMap<const UMurimPlaytestHookSubsystem*, FRtTrackerRegistration>& GetRtTrackerRegistry()
{
	static TMap<const UMurimPlaytestHookSubsystem*, FRtTrackerRegistration> Registry;
	return Registry;
}

// Track observed transitions, including any scripted weather lock. Clock overrides
// can move simulation time backwards, so the game frame orders the samples.
struct FObservedWeather
{
	uint64 Frame;
	int32 TickInDay;
	EMurimWeatherState Current;
	EMurimWeatherState Target;
	bool bForced;
	double Wetness;
	double Puddle;
};

// Only the requesting game's viewport receives these overrides. Leave the world,
// skylight captures, player settings and any other viewport untouched.
class FMurimDiagnosticView final : public FSceneViewExtensionBase
{
public:
	FMurimDiagnosticView(const FAutoRegister& Auto, UGameInstance* Owner, TOptional<float> TargetEV, bool bInNeutral)
	    : FSceneViewExtensionBase(Auto), Game(Owner), FixedEV(TargetEV), bNeutral(bInNeutral)
	{
	}

	bool IsActiveThisFrame_Internal(const FSceneViewExtensionContext& Context) const override
	{
		const UGameViewportClient* Client = Game.IsValid() ? Game->GetGameViewportClient() : nullptr;
		return Client && Context.Viewport && Client->Viewport == Context.Viewport;
	}

	void SetupViewFamily(FSceneViewFamily& Family) override
	{
		if (FixedEV.IsSet())
		{
			Family.ExposureSettings.bFixed = true;
			Family.ExposureSettings.FixedEV100 = FixedEV.GetValue();
			Family.EngineShowFlags.SetLocalExposure(false);
		}
		if (bNeutral)
		{
			Family.EngineShowFlags.SetLightingOnlyOverride(true);
			Family.EngineShowFlags.SetMaterialNormal(false);
			Family.EngineShowFlags.SetMaterialAmbientOcclusion(false);
		}
	}

	void SetupView(FSceneViewFamily& Family, FSceneView& View) override
	{
		bMistHidden = false;
		if (!Family.EngineShowFlags.Fog && Game.IsValid() && Game->GetWorld())
		{
			// Fog already gates aerial perspective, height fog and local volumes. Niagara is independent.
			const auto* TW = Game->GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
			const auto* Mist = TW ? TW->GetBoundVfxComponent(MurimSceneTags::ValleyMistVfx) : nullptr;
			if (Mist && Mist->GetPrimitiveSceneId().IsValid())
			{
				View.HiddenPrimitives.Add(Mist->GetPrimitiveSceneId());
				bMistHidden = true;
			}
		}
	}

	void BeginRenderViewFamily(FSceneViewFamily& Family) override
	{
		// Record the final family after the viewport has applied its own view-mode flags.
		AppliedFrame = GFrameCounter;
		const FSceneView* View = Family.Views.IsEmpty() ? nullptr : Family.Views[0];
		const FEngineShowFlags& Flags = Family.EngineShowFlags;
		bFixedApplied = View && FixedEV.IsSet() && Family.ExposureSettings.bFixed &&
		                Family.ExposureSettings.FixedEV100 == FixedEV.GetValue() && !Flags.LocalExposure;
		bNeutralApplied = View && bNeutral && Flags.LightingOnlyOverride && !Flags.MaterialNormal &&
		                  !Flags.MaterialAmbientOcclusion && View->DiffuseOverrideParameter.W == 0.0f &&
		                  View->SpecularOverrideParameter.W == 0.0f;
	}

	void AppendMetadata(FJsonObject& Root, bool bViewport) const
	{
		const bool bCurrent = bViewport && AppliedFrame.IsSet() && AppliedFrame.GetValue() == GFrameCounter;
		const TSharedRef<FJsonObject> Data = MakeShared<FJsonObject>();
		if (FixedEV.IsSet())
		{
			Data->SetNumberField(TEXT("fixedEV100"), FixedEV.GetValue());
		}
		else
		{
			Data->SetField(TEXT("fixedEV100"), MakeShared<FJsonValueNull>());
		}
		if (bViewport && AppliedFrame.IsSet())
		{
			Data->SetNumberField(TEXT("appliedFrameId"), static_cast<double>(AppliedFrame.GetValue()));
		}
		Data->SetBoolField(TEXT("fixedApplied"), bCurrent && bFixedApplied);
		Data->SetBoolField(TEXT("neutralRequested"), bNeutral);
		Data->SetBoolField(TEXT("neutralApplied"), bCurrent && bNeutralApplied);
		Data->SetBoolField(TEXT("mistHidden"), bCurrent && bMistHidden);
		Root.SetObjectField(TEXT("diagnostics"), Data);
	}

	void Deactivate()
	{
		Game.Reset();
	}

private:
	TWeakObjectPtr<UGameInstance> Game;
	TOptional<float> FixedEV;
	TOptional<uint64> AppliedFrame;
	bool bNeutral;
	bool bFixedApplied = false;
	bool bNeutralApplied = false;
	bool bMistHidden = false;
};

struct FPlaytestExtraState
{
	TUniquePtr<FMurimMotionPngQueue> MotionPng;
	TSharedPtr<FMurimDiagnosticView, ESPMode::ThreadSafe> Diagnostics;
	TWeakObjectPtr<ADirectionalLight> Sun;
	TUniquePtr<FMurimWallPerfAccum> PerfWallAccum;
	TUniquePtr<FMurimWallPerfAccum> ActiveWindowWallAccum;
	FMurimHeroWatchdog HeroWatchdog;
	bool bHasHeroCheckpoint = false;
	FVector HeroCheckpointCm = FVector::ZeroVector;
	int32 LastMissingMaterialCount = -1;
	TArray<FString> LastMissingMaterials;
	static constexpr int32 MaxWeatherSamples = 16;
	TArray<FObservedWeather, TInlineAllocator<MaxWeatherSamples>> WeatherHistory;
	bool bWeatherHistoryTruncated = false;
	bool bHasLockedForcedWeather = false;
	EMurimWeatherState LockedForcedWeather = EMurimWeatherState::Clear;
	bool bPrecipitationSettledForPose = false;
	bool bWaitingPrecipitationSettle = false;
	bool bSavedWasPaused = false;
	int32 SavedYear = 1;
	EMurimSeason SavedSeason = EMurimSeason::Spring;
	int32 SavedDay = 1;
	int32 SavedTickInDay = 14400;
	bool bExplicitCursorOverride = false;
	bool bHasExplicitCursorPos = false;
	FVector2D ExplicitCursorPosPx = FVector2D(945.0, 140.0);
	bool bHasLastAutoCursorPos = false;
	FVector2D LastAutoCursorPosPx = FVector2D::ZeroVector;
	bool bInControlStatePreview = false;
	bool bEnforcedInitialEpicPreset = false;
	int32 LastOffscreenWidth = 0;
	int32 LastOffscreenHeight = 0;
	FString ActiveParityBoard;
	FString ActiveParityBoardFile;
	FString LastRequestedGraphicsPreset;
	bool bCurrentCaptureIsOffscreenUi = false;

	void ObserveWeather(const UMurimTimeWeatherSubsystem& TW)
	{
		const FMurimWeatherSeasonModel& Weather = TW.GetWeatherModel();
		if (!WeatherHistory.IsEmpty() && WeatherHistory.Last().Current == Weather.GetCurrentWeather() &&
		    WeatherHistory.Last().Target == Weather.GetTargetWeather() &&
		    WeatherHistory.Last().bForced == bHasLockedForcedWeather)
		{
			return;
		}
		if (WeatherHistory.Num() == MaxWeatherSamples)
		{
			WeatherHistory.RemoveAt(0, 1, EAllowShrinking::No);
			bWeatherHistoryTruncated = true;
		}
		const FMurimWorldEnvironmentSnapshot& Env = TW.GetEnvironmentSnapshot();
		WeatherHistory.Add(FObservedWeather{GFrameCounter, TW.GetTickInDay(), Weather.GetCurrentWeather(),
		                                    Weather.GetTargetWeather(), bHasLockedForcedWeather, Env.Wetness,
		                                    Env.PuddleFill});
	}

	void Reset()
	{
		*this = FPlaytestExtraState{};
	}
};

TMap<const UMurimPlaytestHookSubsystem*, FPlaytestExtraState>& GetExtraStateRegistry()
{
	static TMap<const UMurimPlaytestHookSubsystem*, FPlaytestExtraState> Registry;
	return Registry;
}

FPlaytestExtraState& GetExtraState(const UMurimPlaytestHookSubsystem* Subsystem)
{
	return GetExtraStateRegistry().FindOrAdd(Subsystem);
}

void EnforceEpicCapturePreset(FPlaytestExtraState& Extra, bool bIsSignOffCapture)
{
	if (!bIsSignOffCapture || Extra.bEnforcedInitialEpicPreset)
	{
		return;
	}
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		FMurimDisplayGraphicsSettings Next = Settings->GetDisplayGraphicsSettings();
		Next.GraphicsQualityPreset = EMurimGraphicsQualityPreset::Epic;
		Next.UpscalerMode = EMurimUpscalerMode::TSR;
		Next.RenderScalePct = 100.0f;
		Next.UpscalerSharpness = 0.35f;
		Settings->ApplyDisplayAndGraphicsSettings(Next);
		Extra.bEnforcedInitialEpicPreset = true;
	}
}

bool TryParseControlStateSuffix(const FString& Suffix, EMurimControlState& OutState)
{
	if (Suffix.Equals(TEXT("idle"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Idle;
		return true;
	}
	if (Suffix.Equals(TEXT("hover"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Hover;
		return true;
	}
	if (Suffix.Equals(TEXT("pressed"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Pressed;
		return true;
	}
	if (Suffix.Equals(TEXT("selected"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Selected;
		return true;
	}
	if (Suffix.Equals(TEXT("disabled"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Disabled;
		return true;
	}
	return false;
}

bool FindArrangedWidgetRectRecursive(const TSharedRef<SWidget>& Widget, const FGeometry& Geo, const SWidget* TargetPtr,
                                     FSlateRect& OutRect)
{
	if (&Widget.Get() == TargetPtr)
	{
		OutRect = Geo.GetLayoutBoundingRect();
		return true;
	}
	if (Widget->GetVisibility() == EVisibility::Collapsed)
	{
		return false;
	}
	FArrangedChildren Arranged(EVisibility::All);
	Widget->ArrangeChildren(Geo, Arranged);
	for (int32 Idx = 0; Idx < Arranged.Num(); ++Idx)
	{
		const FArrangedWidget& Child = Arranged[Idx];
		if (FindArrangedWidgetRectRecursive(Child.Widget, Child.Geometry, TargetPtr, OutRect))
		{
			return true;
		}
	}
	return false;
}

bool TryMeasureWidgetRectInRoot(const UUserWidget* RootWidget, const UWidget* TargetWidget, int32 TargetW,
                                int32 TargetH, FIntRect& OutRect, bool bAssumeUnscaledOffscreen = false)
{
	if (!RootWidget || !TargetWidget || TargetW <= 0 || TargetH <= 0)
	{
		return false;
	}
	UUserWidget* MutableRoot = const_cast<UUserWidget*>(RootWidget);
	UWidget* MutableTarget = const_cast<UWidget*>(TargetWidget);
	const TSharedPtr<SWidget> TargetSlate = MutableTarget->GetCachedWidget();
	if (TargetSlate.IsValid())
	{
		const float ViewportScale =
		    bAssumeUnscaledOffscreen ? 1.0f : FMath::Max(0.25f, UWidgetLayoutLibrary::GetViewportScale(MutableRoot));
		const FVector2D LocalVp = FVector2D(static_cast<float>(TargetW), static_cast<float>(TargetH)) / ViewportScale;
		const FGeometry RootGeo = FGeometry::MakeRoot(LocalVp, FSlateLayoutTransform(ViewportScale));
		const TSharedRef<SWidget> RootSlate = MutableRoot->TakeWidget();
		RootSlate->SlatePrepass(ViewportScale);
		FSlateRect FoundRect;
		if (FindArrangedWidgetRectRecursive(RootSlate, RootGeo, TargetSlate.Get(), FoundRect) &&
		    FoundRect.GetSize().X > 1.0f && FoundRect.GetSize().Y > 1.0f)
		{
			const int32 X0 = FMath::Clamp(FMath::FloorToInt(FoundRect.Left), 0, TargetW - 1);
			const int32 Y0 = FMath::Clamp(FMath::FloorToInt(FoundRect.Top), 0, TargetH - 1);
			const int32 X1 = FMath::Clamp(FMath::CeilToInt(FoundRect.Right), X0 + 1, TargetW);
			const int32 Y1 = FMath::Clamp(FMath::CeilToInt(FoundRect.Bottom), Y0 + 1, TargetH);
			OutRect = FIntRect(X0, Y0, X1, Y1);
			return true;
		}
	}

	const FGeometry RootGeo = RootWidget->GetCachedGeometry();
	const FGeometry ChildGeo = TargetWidget->GetCachedGeometry();
	const FVector2D RootSize = RootGeo.GetAbsoluteSize();
	const FVector2D ChildSize = ChildGeo.GetAbsoluteSize();
	if (RootSize.X <= 1.0f || RootSize.Y <= 1.0f || ChildSize.X <= 1.0f || ChildSize.Y <= 1.0f)
	{
		return false;
	}
	const FVector2D RootPos = RootGeo.GetAbsolutePosition();
	const FVector2D ChildPos = ChildGeo.GetAbsolutePosition();
	const double ScaleX = static_cast<double>(TargetW) / static_cast<double>(RootSize.X);
	const double ScaleY = static_cast<double>(TargetH) / static_cast<double>(RootSize.Y);
	const int32 X0 = FMath::Clamp(FMath::FloorToInt((ChildPos.X - RootPos.X) * ScaleX), 0, TargetW - 1);
	const int32 Y0 = FMath::Clamp(FMath::FloorToInt((ChildPos.Y - RootPos.Y) * ScaleY), 0, TargetH - 1);
	const int32 X1 = FMath::Clamp(FMath::CeilToInt((ChildPos.X - RootPos.X + ChildSize.X) * ScaleX), X0 + 1, TargetW);
	const int32 Y1 = FMath::Clamp(FMath::CeilToInt((ChildPos.Y - RootPos.Y + ChildSize.Y) * ScaleY), Y0 + 1, TargetH);
	OutRect = FIntRect(X0, Y0, X1, Y1);
	return true;
}

bool TryMeasureUnionRect(const UUserWidget* RootWidget, const TArray<const UWidget*>& Widgets, int32 TargetW,
                         int32 TargetH, int32 PadPx, FIntRect& OutRect, bool bAssumeUnscaledOffscreen = false)
{
	bool bAny = false;
	FIntRect Acc(TargetW, TargetH, 0, 0);
	for (const UWidget* W : Widgets)
	{
		FIntRect R;
		if (TryMeasureWidgetRectInRoot(RootWidget, W, TargetW, TargetH, R, bAssumeUnscaledOffscreen))
		{
			Acc.Min.X = FMath::Min(Acc.Min.X, R.Min.X);
			Acc.Min.Y = FMath::Min(Acc.Min.Y, R.Min.Y);
			Acc.Max.X = FMath::Max(Acc.Max.X, R.Max.X);
			Acc.Max.Y = FMath::Max(Acc.Max.Y, R.Max.Y);
			bAny = true;
		}
	}
	if (!bAny)
	{
		return false;
	}
	OutRect = FIntRect(FMath::Clamp(Acc.Min.X - PadPx, 0, TargetW - 1), FMath::Clamp(Acc.Min.Y - PadPx, 0, TargetH - 1),
	                   FMath::Clamp(Acc.Max.X + PadPx, 1, TargetW), FMath::Clamp(Acc.Max.Y + PadPx, 1, TargetH));
	return OutRect.Width() > 2 && OutRect.Height() > 2;
}

TArray<TSharedPtr<FJsonValue>> MakeRectJsonArray(const FIntRect& R)
{
	TArray<TSharedPtr<FJsonValue>> Arr;
	Arr.Add(MakeShared<FJsonValueNumber>(R.Min.X));
	Arr.Add(MakeShared<FJsonValueNumber>(R.Min.Y));
	Arr.Add(MakeShared<FJsonValueNumber>(R.Max.X));
	Arr.Add(MakeShared<FJsonValueNumber>(R.Max.Y));
	return Arr;
}

TSharedPtr<FJsonObject> BuildPt13WidgetBoundsObject(const UWorld* World, const FPlaytestExtraState& Extra,
                                                    const FString& CleanName, int32 TargetW, int32 TargetH,
                                                    bool bAssumeUnscaledOffscreen)
{
	const UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	if (!UI)
	{
		return nullptr;
	}
	TSharedRef<FJsonObject> Bounds = MakeShared<FJsonObject>();
	if (Extra.bExplicitCursorOverride && Extra.bHasExplicitCursorPos)
	{
		const int32 CX = FMath::RoundToInt(Extra.ExplicitCursorPosPx.X);
		const int32 CY = FMath::RoundToInt(Extra.ExplicitCursorPosPx.Y);
		const FIntRect PtrRect(FMath::Clamp(CX - 16, 0, TargetW - 1), FMath::Clamp(CY - 12, 0, TargetH - 1),
		                       FMath::Clamp(CX + 84, 1, TargetW), FMath::Clamp(CY + 68, 1, TargetH));
		Bounds->SetArrayField(TEXT("pointer"), MakeRectJsonArray(PtrRect));
	}
	if (CleanName.StartsWith(TEXT("_PT-13-st-pass-")))
	{
		if (const UMurimPassTimeModalWidget* Pass = UI->GetPassTimeModalWidget())
		{
			FIntRect R;
			const TArray<const UWidget*> PresetWidgets = {
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::NextDawn).OuterFrame,
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::NextDay).OuterFrame,
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::NextDusk).OuterFrame,
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::NextNight).OuterFrame,
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::PlusOneDay).OuterFrame,
			    Pass->GetPresetButtonRefs(EMurimPassTimePreset::NextSeason).OuterFrame,
			};
			if (TryMeasureUnionRect(Pass, PresetWidgets, TargetW, TargetH, 8, R, bAssumeUnscaledOffscreen))
			{
				Bounds->SetArrayField(TEXT("passTimePresets"), MakeRectJsonArray(R));
			}
			const TArray<const UWidget*> ActionWidgets = {Pass->GetCancelButtonRefs().OuterFrame,
			                                              Pass->GetConfirmButtonRefs().OuterFrame};
			if (TryMeasureUnionRect(Pass, ActionWidgets, TargetW, TargetH, 8, R, bAssumeUnscaledOffscreen))
			{
				Bounds->SetArrayField(TEXT("actionButtons"), MakeRectJsonArray(R));
			}
			if (TryMeasureWidgetRectInRoot(Pass, Pass->GetModalFrameBorder(), TargetW, TargetH, R,
			                               bAssumeUnscaledOffscreen))
			{
				Bounds->SetArrayField(TEXT("modalOverview"), MakeRectJsonArray(R));
			}
		}
		return Bounds;
	}
	if (const UMurimSettingsModalWidget* Settings = UI->GetSettingsModalWidget())
	{
		FIntRect R;
		const TArray<const UWidget*> TabWidgets = {
		    Settings->GetTabDisplayButtonRefs().OuterFrame, Settings->GetTabGraphicsButtonRefs().OuterFrame,
		    Settings->GetTabCameraButtonRefs().OuterFrame, Settings->GetTabControlsButtonRefs().OuterFrame};
		if (TryMeasureUnionRect(Settings, TabWidgets, TargetW, TargetH, 6, R, bAssumeUnscaledOffscreen))
		{
			Bounds->SetArrayField(TEXT("tabButtons"), MakeRectJsonArray(R));
		}
		const TArray<const UWidget*> DispWidgets = {Settings->GetWindowModeWidget(), Settings->GetVSyncWidget(),
		                                            Settings->GetVSyncStatusWidget()};
		if (TryMeasureUnionRect(Settings, DispWidgets, TargetW, TargetH, 20, R, bAssumeUnscaledOffscreen))
		{
			Bounds->SetArrayField(TEXT("dropdownsCheckbox"), MakeRectJsonArray(R));
		}
		const TArray<const UWidget*> CamWidgets = {
		    Settings->GetInvertLookYWidget(), Settings->GetInvertLookYStatusWidget(),
		    Settings->GetBaseFlightSpeedWidget(), Settings->GetBaseFlightSpeedValueWidget()};
		if (TryMeasureUnionRect(Settings, CamWidgets, TargetW, TargetH, 24, R, bAssumeUnscaledOffscreen))
		{
			Bounds->SetArrayField(TEXT("slidersCheckbox"), MakeRectJsonArray(R));
		}
		const TArray<const UWidget*> ActionWidgets = {Settings->GetBackButtonRefs().OuterFrame,
		                                              Settings->GetApplyButtonRefs().OuterFrame};
		if (TryMeasureUnionRect(Settings, ActionWidgets, TargetW, TargetH, 8, R, bAssumeUnscaledOffscreen))
		{
			Bounds->SetArrayField(TEXT("actionButtons"), MakeRectJsonArray(R));
		}
		if (TryMeasureWidgetRectInRoot(Settings, Settings->GetModalFrameBorder(), TargetW, TargetH, R,
		                               bAssumeUnscaledOffscreen))
		{
			Bounds->SetArrayField(TEXT("modalOverview"), MakeRectJsonArray(R));
		}
	}
	return Bounds;
}

FVector2D ComputeModalCursorPreviewPosition(UWorld* World, EMurimGameSessionState State, int32 TargetW, int32 TargetH,
                                            bool bAssumeUnscaledOffscreen = false)
{
	const float W = static_cast<float>(FMath::Max(1280, TargetW));
	const float H = static_cast<float>(FMath::Max(720, TargetH));
	if (State == EMurimGameSessionState::PassTimeModal)
	{
		if (const UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr)
		{
			if (const UMurimPassTimeModalWidget* Pass = UI->GetPassTimeModalWidget())
			{
				FIntRect ConfirmRect;
				if (TryMeasureWidgetRectInRoot(Pass, Pass->GetConfirmButtonRefs().OuterFrame, TargetW, TargetH,
				                               ConfirmRect, bAssumeUnscaledOffscreen))
				{
					return FVector2D(
					    static_cast<float>(ConfirmRect.Min.X) + static_cast<float>(ConfirmRect.Width()) * 0.62f,
					    static_cast<float>(ConfirmRect.Min.Y) + static_cast<float>(ConfirmRect.Height()) * 0.52f);
				}
			}
		}
		return FVector2D(W * 0.50f + 150.0f, H * 0.50f + 262.0f);
	}
	switch (State)
	{
	case EMurimGameSessionState::TitleScreen:
		return FVector2D(W * 0.05f + 280.0f, H * 0.50f + 34.0f);
	case EMurimGameSessionState::PauseMenu:
		return FVector2D(W * 0.50f + 100.0f, H * 0.50f - 12.0f);
	case EMurimGameSessionState::SettingsModal:
	default:
		return FVector2D(W * 0.50f + 180.0f, H * 0.50f - 145.0f);
	}
}

bool EnsureModalCursorPreviewState(UWorld* World, const AMurimGameMode* GM, FPlaytestExtraState& Extra, int32 TargetW,
                                   int32 TargetH)
{
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	if (!UI || !GM)
	{
		return false;
	}
	const EMurimGameSessionState SessionState = GM->GetSessionState();
	if (SessionState == EMurimGameSessionState::LiveCity)
	{
		Extra.bHasLastAutoCursorPos = false;
		if (UI->IsCursorPreviewVisible() && !Extra.bExplicitCursorOverride)
		{
			FMurimPlaytestStep HideStep;
			HideStep.Op = TEXT("ui_show_cursor_preview");
			HideStep.CursorState = TEXT("Hide");
			UI->HandlePlaytestCursorPreview(HideStep);
		}
		return false;
	}
	if (Extra.bExplicitCursorOverride || Extra.bInControlStatePreview)
	{
		return false;
	}
	const bool bWasVisible = UI->IsCursorPreviewVisible();
	const FVector2D Pos = ComputeModalCursorPreviewPosition(World, SessionState, TargetW, TargetH, false);
	const bool bMoved = !Extra.bHasLastAutoCursorPos || FVector2D::Distance(Pos, Extra.LastAutoCursorPosPx) > 1.0;
	Extra.LastAutoCursorPosPx = Pos;
	Extra.bHasLastAutoCursorPos = true;
	FMurimPlaytestStep ShowStep;
	ShowStep.Op = TEXT("ui_show_cursor_preview");
	ShowStep.CursorState = TEXT("Default");
	ShowStep.X = Pos.X;
	ShowStep.Y = Pos.Y;
	UI->HandlePlaytestCursorPreview(ShowStep);
	return !bWasVisible || bMoved;
}

TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> FindRtTracker(const UMurimPlaytestHookSubsystem* Subsystem)
{
	if (const FRtTrackerRegistration* Entry = GetRtTrackerRegistry().Find(Subsystem))
	{
		return Entry->Tracker;
	}
	return nullptr;
}

void EnqueueRtFrameSample(const UMurimPlaytestHookSubsystem* Subsystem)
{
	const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = FindRtTracker(Subsystem);
	if (!Tracker.IsValid())
	{
		return;
	}
	TWeakPtr<FRtCpuTracker, ESPMode::ThreadSafe> WeakTracker = Tracker;
	ENQUEUE_RENDER_COMMAND(MurimMarkRtSampledFrame)(
	    [WeakTracker](FRHICommandListImmediate&)
	    {
		    if (const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Pinned = WeakTracker.Pin())
		    {
			    Pinned->MarkFrameSampledOnRT();
		    }
	    });
}

void EnsureRtTrackerRegistered(const UMurimPlaytestHookSubsystem* Subsystem)
{
	if (!Subsystem)
	{
		return;
	}
	FRtTrackerRegistration& Entry = GetRtTrackerRegistry().FindOrAdd(Subsystem);
	if (Entry.Tracker.IsValid() && Entry.EndFrameHandle.IsValid())
	{
		return;
	}
	TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = MakeShared<FRtCpuTracker, ESPMode::ThreadSafe>();
	TWeakPtr<FRtCpuTracker, ESPMode::ThreadSafe> WeakTracker = Tracker;
	Entry.Tracker = Tracker;
	Entry.EndFrameHandle = FCoreDelegates::OnEndFrameRT.AddLambda(
	    [WeakTracker]()
	    {
		    if (const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Pinned = WeakTracker.Pin())
		    {
			    Pinned->OnEndFrameRT();
		    }
	    });
}

void UnregisterRtTracker(const UMurimPlaytestHookSubsystem* Subsystem)
{
	FRtTrackerRegistration Removed;
	if (!GetRtTrackerRegistry().RemoveAndCopyValue(Subsystem, Removed))
	{
		return;
	}
	if (Removed.EndFrameHandle.IsValid())
	{
		FCoreDelegates::OnEndFrameRT.Remove(Removed.EndFrameHandle);
		if (IsInGameThread() && GIsThreadedRendering)
		{
			FlushRenderingCommands();
		}
	}
	Removed.Tracker.Reset();
}

void ResetRtCpuSampling(const UMurimPlaytestHookSubsystem* Subsystem)
{
	EnsureRtTrackerRegistered(Subsystem);
	if (const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = FindRtTracker(Subsystem))
	{
		if (IsInGameThread() && GIsThreadedRendering)
		{
			FlushRenderingCommands();
		}
		Tracker->Reset();
	}
}
} // namespace
#endif

bool UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild()
{
#if !UE_BUILD_SHIPPING
	return true;
#else
	return false;
#endif
}

bool UMurimPlaytestHookSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if !UE_BUILD_SHIPPING
	return Super::ShouldCreateSubsystem(Outer);
#else
	return false;
#endif
}

void UMurimPlaytestHookSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
#if !UE_BUILD_SHIPPING
	// Defer OnEndFrameRT registration until a playtest script or perf window actually starts.
	ParseCommandLineFlags();
	RegisterConsoleCommands();
#endif
}

void UMurimPlaytestHookSubsystem::Deinitialize()
{
#if !UE_BUILD_SHIPPING
	UnregisterRtTracker(this);
	if (bWaitingForScreenshot && FScreenshotRequest::IsScreenshotRequested())
	{
		FScreenshotRequest::Reset();
	}
	RestoreDiagnosticOverrides();
	ResetCaptureState();
	GetExtraStateRegistry().Remove(this);
	bCursorHiddenForCapture = false;
	bScriptCursorHidden = true;
	WorkingBitmap.Reset();
	WorkingPngBytes.Reset();
	UiHookHandler.Unbind();
	UnregisterConsoleCommands();
	Steps.Reset();
	BatchScriptQueue.Reset();
	BatchScriptIndex = 0;
	CompletedBatchScripts = 0;
	bBatchModeActive = false;
	AssertionLogLines.Reset();
	DestroyCachedOffscreenCaptureActor();
	if (IsValid(CachedOffscreenSceneRT))
	{
		CachedOffscreenSceneRT->ReleaseResource();
	}
	CachedOffscreenSceneRT = nullptr;
	if (IsValid(CachedOffscreenUiRT))
	{
		CachedOffscreenUiRT->ReleaseResource();
	}
	CachedOffscreenUiRT = nullptr;
#endif
	Super::Deinitialize();
}

void UMurimPlaytestHookSubsystem::Tick(float DeltaTime)
{
#if !UE_BUILD_SHIPPING
	AdvanceScript(DeltaTime);
#endif
}

TStatId UMurimPlaytestHookSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimPlaytestHookSubsystem, STATGROUP_Tickables);
}

bool UMurimPlaytestHookSubsystem::IsTickable() const
{
#if !UE_BUILD_SHIPPING
	return bScriptRunning;
#else
	return false;
#endif
}

#if !UE_BUILD_SHIPPING
namespace
{
EMurimSeason IntToSeason(int32 Idx)
{
	return static_cast<EMurimSeason>(FMath::Clamp(Idx, 0, 3));
}

EMurimWeatherState IntToWeather(int32 Idx)
{
	return static_cast<EMurimWeatherState>(FMath::Clamp(Idx, 0, 3));
}

struct FMurimTextureMemSnapshot
{
	double TotalTextureMiB = 0.0;
	double NonStreamingMiB = 0.0;
	double RenderTargetPoolMiB = 0.0;
};

FMurimTextureMemSnapshot QueryTextureAndRtMemSnapshot()
{
	FMurimTextureMemSnapshot Out;
	if (GDynamicRHI != nullptr)
	{
		FTextureMemoryStats TexStats;
		RHIGetTextureMemoryStats(TexStats);
		Out.TotalTextureMiB =
		    static_cast<double>(TexStats.StreamingMemorySize + TexStats.NonStreamingMemorySize) / (1024.0 * 1024.0);
		Out.NonStreamingMiB = static_cast<double>(TexStats.NonStreamingMemorySize) / (1024.0 * 1024.0);
	}
	uint32 WholeCount = 0;
	uint32 WholePoolKB = 0;
	uint32 UsedKB = 0;
	GRenderTargetPool.GetStats(WholeCount, WholePoolKB, UsedKB);
	Out.RenderTargetPoolMiB = static_cast<double>(WholePoolKB) / 1024.0;
	return Out;
}

double QueryAssetVramMiB()
{
	return QueryTextureAndRtMemSnapshot().TotalTextureMiB;
}

const TCHAR* GraphicsPresetToString(EMurimGraphicsQualityPreset Preset)
{
	switch (Preset)
	{
	case EMurimGraphicsQualityPreset::Low:
		return TEXT("Low");
	case EMurimGraphicsQualityPreset::Medium:
		return TEXT("Medium");
	case EMurimGraphicsQualityPreset::High:
		return TEXT("High");
	case EMurimGraphicsQualityPreset::Epic:
		return TEXT("Epic");
	case EMurimGraphicsQualityPreset::Cinematic:
		return TEXT("Cinematic");
	default:
		return TEXT("High");
	}
}

// Murim sets resolution independently of the preset. UE's GetSingleQualityLevel
// compares against the engine defaults (e.g. Low at 50%), even for Low at 100%.
// Match every quality group and verify the requested render scale separately.
int32 MatchGraphicsPreset(const Scalability::FQualityLevels& Actual, float RenderScale, float ScreenPercentage)
{
	const int32 Level = Actual.ViewDistanceQuality;
	if (Level < 0 || Level > 4 || !FMath::IsNearlyEqual(ScreenPercentage, RenderScale, 0.01f))
	{
		return INDEX_NONE;
	}
	Scalability::FQualityLevels Expected(false);
	Expected.SetFromSingleQualityLevel(Level);
	Expected.ResolutionQuality = RenderScale;
	return Actual == Expected ? Level : INDEX_NONE;
}

int32 EffectiveGraphicsLevel(const UMurimUserSettings* Settings)
{
	const IConsoleVariable* Scale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	return Settings && Scale
	           ? MatchGraphicsPreset(Scalability::GetQualityLevels(), Settings->GetRenderScalePct(), Scale->GetFloat())
	           : INDEX_NONE;
}

const TCHAR* EffectiveGraphicsPresetName(int32 Level)
{
	return Level == INDEX_NONE ? TEXT("Custom")
	                           : GraphicsPresetToString(static_cast<EMurimGraphicsQualityPreset>(Level));
}

const TCHAR* WeatherStateToString(EMurimWeatherState State)
{
	switch (State)
	{
	case EMurimWeatherState::Clear:
		return TEXT("Clear");
	case EMurimWeatherState::OvercastMist:
		return TEXT("OvercastMist");
	case EMurimWeatherState::Rain:
		return TEXT("Rain");
	case EMurimWeatherState::Snow:
		return TEXT("Snow");
	default:
		return TEXT("Clear");
	}
}

uint64 ComputeNonNaniteStaticMeshGeometryBytes()
{
	uint64 TotalBytes = 0;
	for (TObjectIterator<UStaticMesh> It; It; ++It)
	{
		const UStaticMesh* Mesh = *It;
		if (!IsValid(Mesh) || Mesh->HasValidNaniteData())
		{
			continue;
		}
		const FStaticMeshRenderData* RenderData = Mesh->GetRenderData();
		if (!RenderData)
		{
			continue;
		}
		for (const FStaticMeshLODResources& LOD : RenderData->LODResources)
		{
			TotalBytes += static_cast<uint64>(LOD.VertexBuffers.StaticMeshVertexBuffer.GetResourceSize());
			TotalBytes += static_cast<uint64>(LOD.VertexBuffers.PositionVertexBuffer.GetStride()) *
			              static_cast<uint64>(LOD.VertexBuffers.PositionVertexBuffer.GetNumVertices());
			TotalBytes += static_cast<uint64>(LOD.VertexBuffers.ColorVertexBuffer.GetStride()) *
			              static_cast<uint64>(LOD.VertexBuffers.ColorVertexBuffer.GetNumVertices());
			const uint64 IndexStride = LOD.IndexBuffer.Is32Bit() ? 4ULL : 2ULL;
			TotalBytes += IndexStride * static_cast<uint64>(LOD.IndexBuffer.GetNumIndices());
			TotalBytes += IndexStride * static_cast<uint64>(LOD.DepthOnlyIndexBuffer.GetNumIndices());
		}
	}
	return TotalBytes;
}

double CyclesToValidMs(uint32 Cycles)
{
	// Ignore zeroed counters and uint32 wraparound/underflow artifacts
	// (e.g. SlateRHIRenderer's first PresentWindow_RenderThread timestamp delta).
	if (Cycles == 0u || Cycles >= 0x80000000u)
	{
		return 0.0;
	}
	const float Ms = FPlatformTime::ToMilliseconds(Cycles);
	return (FMath::IsFinite(Ms) && Ms >= 0.0f) ? static_cast<double>(Ms) : 0.0;
}

/**
 * Queries the calling OS thread's accumulated Kernel + User CPU execution time in seconds.
 * In UE 5.8 Windows D3D12 (SlateRHIRenderer.cpp:1290-1371), GRenderThreadTime tracks
 * (ThreadTime - RenderThreadIdle), where QueueIndex == 1 waits (WaitOnRHIThreadFence /
 * FlushRHIThread in RHICommandList.cpp:1659, 1940-1962 -> TaskGraph.cpp:741-745, 784) set
 * bIgnoreThreadIdleStats=true, RHI-thread Present waits (D3D12Viewport.cpp:696, 914-929)
 * fail IsInRenderingThread(), and ParkingLot waits (RenderingThread.cpp:1950, 2178) emit no
 * FScopeIdle, leaving RenderThreadIdle == GSwapBufferTime (~0.0064 ms) and making
 * GRenderThreadTime equal to full FrameTime. OS thread CPU time excludes all wait/idle blocks.
 */
double QueryCurrentThreadCpuSeconds()
{
#if PLATFORM_WINDOWS
	FILETIME CreationTime = {0, 0};
	FILETIME ExitTime = {0, 0};
	FILETIME KernelTime = {0, 0};
	FILETIME UserTime = {0, 0};
	if (::GetThreadTimes(::GetCurrentThread(), &CreationTime, &ExitTime, &KernelTime, &UserTime) != 0)
	{
		const uint64 KernelTicks =
		    (static_cast<uint64>(KernelTime.dwHighDateTime) << 32) | static_cast<uint64>(KernelTime.dwLowDateTime);
		const uint64 UserTicks =
		    (static_cast<uint64>(UserTime.dwHighDateTime) << 32) | static_cast<uint64>(UserTime.dwLowDateTime);
		// Windows FILETIME ticks represent 100-nanosecond intervals (1e-7 sec per tick).
		return static_cast<double>(KernelTicks + UserTicks) * 1.0e-7;
	}
	return -1.0;
#elif PLATFORM_UNIX
	struct timespec Ts = {0, 0};
	if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &Ts) == 0)
	{
		return static_cast<double>(Ts.tv_sec) + static_cast<double>(Ts.tv_nsec) * 1.0e-9;
	}
	return -1.0;
#else
	return -1.0;
#endif
}

void ParseV014StepFields(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	double TmpNum = 0.0;
	if (Obj.TryGetNumberField(TEXT("flightSpeed"), TmpNum))
	{
		OutStep.FlightSpeedCmPerSec = static_cast<float>(TmpNum);
		OutStep.bHasFlightSpeed = true;
	}
	if (Obj.TryGetNumberField(TEXT("renderScale"), TmpNum))
	{
		OutStep.RenderScalePct = static_cast<float>(TmpNum);
		OutStep.bHasRenderScale = true;
	}
	if (Obj.TryGetNumberField(TEXT("sharpness"), TmpNum))
	{
		OutStep.Sharpness = static_cast<float>(TmpNum);
		OutStep.bHasSharpness = true;
	}
	OutStep.bHasInvertLookY = Obj.TryGetBoolField(TEXT("invertLookY"), OutStep.bInvertLookY);
	Obj.TryGetNumberField(TEXT("customHours"), OutStep.CustomHours);
	Obj.TryGetBoolField(TEXT("alt"), OutStep.bAlt);
	Obj.TryGetBoolField(TEXT("ctrl"), OutStep.bCtrl);
	Obj.TryGetStringField(TEXT("upscaler"), OutStep.Upscaler);
}

bool TryParsePresetName(const FString& Raw, EMurimGraphicsQualityPreset& OutPreset)
{
	if (Raw.Equals(TEXT("Low"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimGraphicsQualityPreset::Low;
		return true;
	}
	if (Raw.Equals(TEXT("Medium"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimGraphicsQualityPreset::Medium;
		return true;
	}
	if (Raw.Equals(TEXT("High"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimGraphicsQualityPreset::High;
		return true;
	}
	if (Raw.Equals(TEXT("Epic"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimGraphicsQualityPreset::Epic;
		return true;
	}
	if (Raw.Equals(TEXT("Cinematic"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimGraphicsQualityPreset::Cinematic;
		return true;
	}
	return false;
}

bool TryParseUpscalerName(const FString& Raw, EMurimUpscalerMode& OutMode)
{
	if (Raw.Equals(TEXT("TSR"), ESearchCase::IgnoreCase))
	{
		OutMode = EMurimUpscalerMode::TSR;
		return true;
	}
	if (Raw.Equals(TEXT("DLSS"), ESearchCase::IgnoreCase))
	{
		OutMode = EMurimUpscalerMode::DLSS;
		return true;
	}
	if (Raw.Equals(TEXT("DLAA"), ESearchCase::IgnoreCase))
	{
		OutMode = EMurimUpscalerMode::DLAA;
		return true;
	}
	if (Raw.Equals(TEXT("FSR"), ESearchCase::IgnoreCase))
	{
		OutMode = EMurimUpscalerMode::FSR;
		return true;
	}
	if (Raw.Equals(TEXT("XeSS"), ESearchCase::IgnoreCase))
	{
		OutMode = EMurimUpscalerMode::XeSS;
		return true;
	}
	return false;
}

void ApplyGraphicsPresetStep(const FMurimPlaytestStep& Step)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	FMurimDisplayGraphicsSettings Next = Settings->GetDisplayGraphicsSettings();
	EMurimGraphicsQualityPreset ParsedPreset = Next.GraphicsQualityPreset;
	if (!Step.Target.IsEmpty() && TryParsePresetName(Step.Target, ParsedPreset))
	{
		Next.GraphicsQualityPreset = ParsedPreset;
	}
	EMurimUpscalerMode ParsedMode = Next.UpscalerMode;
	if (!Step.Upscaler.IsEmpty() && TryParseUpscalerName(Step.Upscaler, ParsedMode))
	{
		Next.UpscalerMode = ParsedMode;
	}
	if (Step.bHasRenderScale)
	{
		Next.RenderScalePct = Step.RenderScalePct;
	}
	if (Step.bHasSharpness)
	{
		Next.UpscalerSharpness = Step.Sharpness;
	}
	Settings->ApplyDisplayAndGraphicsSettings(Next);
}

void ApplyCameraSettingsStep(const FMurimPlaytestStep& Step)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	FMurimCameraUserSettings Next = Settings->GetCameraUserSettings();
	Next.MouseLookSensitivity = Step.Sensitivity;
	if (Step.bHasInvertLookY)
	{
		Next.bInvertLookY = Step.bInvertLookY;
	}
	if (Step.bHasFlightSpeed)
	{
		Next.BaseFlightSpeedCmPerSec = Step.FlightSpeedCmPerSec;
	}
	Settings->SetCameraUserSettings(Next);
}

bool EvaluateGraphicsStateAssert(const FMurimPlaytestStep& Step, FString& OutDetail)
{
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		OutDetail = TEXT("missing UMurimUserSettings");
		return false;
	}
	bool bPass = true;
	EMurimGraphicsQualityPreset ExpectedPreset = EMurimGraphicsQualityPreset::High;
	if (!Step.Target.IsEmpty() && TryParsePresetName(Step.Target, ExpectedPreset))
	{
		bPass = bPass && (Settings->GetGraphicsQualityPreset() == ExpectedPreset);
	}
	EMurimUpscalerMode ExpectedMode = EMurimUpscalerMode::TSR;
	if (!Step.Upscaler.IsEmpty() && TryParseUpscalerName(Step.Upscaler, ExpectedMode))
	{
		bPass = bPass && (Settings->GetUpscalerMode() == ExpectedMode);
	}
	if (Step.bHasRenderScale)
	{
		bPass = bPass && FMath::IsNearlyEqual(Settings->GetRenderScalePct(), Step.RenderScalePct, 0.5f);
	}
	if (Step.bHasSharpness)
	{
		bPass = bPass && FMath::IsNearlyEqual(Settings->GetUpscalerSharpness(), Step.Sharpness, 0.02f);
	}
	// The setting can say one thing while the engine runs another, so compare the engine's own quality level too.
	const int32 EngineLevel = EffectiveGraphicsLevel(Settings);
	EMurimGraphicsQualityPreset ExpectedLevel = EMurimGraphicsQualityPreset::High;
	if (!Step.ExpectedEffectivePreset.IsEmpty())
	{
		bPass = bPass && TryParsePresetName(Step.ExpectedEffectivePreset, ExpectedLevel) &&
		        EngineLevel == static_cast<int32>(ExpectedLevel);
	}
	OutDetail = FString::Printf(TEXT("preset=%d engine=%d upscaler=%d scale=%.1f sharp=%.2f"),
	                            static_cast<int32>(Settings->GetGraphicsQualityPreset()), EngineLevel,
	                            static_cast<int32>(Settings->GetUpscalerMode()), Settings->GetRenderScalePct(),
	                            Settings->GetUpscalerSharpness());
	return bPass;
}

void AppendGraphicsAndCameraTelemetry(FJsonObject& Root)
{
	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Root.SetNumberField(TEXT("graphicsQualityPreset"), static_cast<int32>(Settings->GetGraphicsQualityPreset()));
		Root.SetNumberField(TEXT("upscalerMode"), static_cast<int32>(Settings->GetUpscalerMode()));
		Root.SetNumberField(TEXT("renderScalePct"), Settings->GetRenderScalePct());
		Root.SetNumberField(TEXT("upscalerSharpness"), Settings->GetUpscalerSharpness());
		Root.SetNumberField(TEXT("mouseLookSensitivity"), Settings->GetMouseLookSensitivity());
		Root.SetBoolField(TEXT("invertLookY"), Settings->IsInvertLookYEnabled());
		Root.SetNumberField(TEXT("baseFlightSpeedCmPerSec"), Settings->GetBaseFlightSpeedCmPerSec());
	}
}

void ParseStepCommonAndMotionFields(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	Obj.TryGetStringField(TEXT("target"), OutStep.Target);
	Obj.TryGetStringField(TEXT("output"), OutStep.OutputName);
	Obj.TryGetNumberField(TEXT("durationSec"), OutStep.DurationSec);
	Obj.TryGetNumberField(TEXT("frames"), OutStep.WaitFrames);
	Obj.TryGetNumberField(TEXT("ticks"), OutStep.Ticks);
	Obj.TryGetNumberField(TEXT("year"), OutStep.Year);
	Obj.TryGetNumberField(TEXT("season"), OutStep.Season);
	Obj.TryGetNumberField(TEXT("day"), OutStep.Day);
	Obj.TryGetNumberField(TEXT("tickInDay"), OutStep.TickInDay);
	Obj.TryGetNumberField(TEXT("speed"), OutStep.Speed);
	Obj.TryGetBoolField(TEXT("flag"), OutStep.bFlag);
	Obj.TryGetNumberField(TEXT("x"), OutStep.X);
	Obj.TryGetNumberField(TEXT("y"), OutStep.Y);
	Obj.TryGetNumberField(TEXT("z"), OutStep.Z);
	Obj.TryGetNumberField(TEXT("yaw"), OutStep.YawDeg);
	Obj.TryGetNumberField(TEXT("pitch"), OutStep.PitchDeg);
	Obj.TryGetNumberField(TEXT("forward"), OutStep.Forward);
	Obj.TryGetNumberField(TEXT("right"), OutStep.Right);
	Obj.TryGetNumberField(TEXT("up"), OutStep.Up);
	double TmpNum = 0.0;
	if (Obj.TryGetNumberField(TEXT("wheel"), TmpNum))
	{
		OutStep.WheelNotches = static_cast<float>(TmpNum);
	}
	if (Obj.TryGetNumberField(TEXT("sensitivity"), TmpNum))
	{
		OutStep.Sensitivity = static_cast<float>(TmpNum);
	}
	Obj.TryGetNumberField(TEXT("width"), OutStep.Width);
	Obj.TryGetNumberField(TEXT("height"), OutStep.Height);
}

void ParseStepWeatherAndUiFields(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	Obj.TryGetNumberField(TEXT("minValue"), OutStep.MinDelta);
	Obj.TryGetNumberField(TEXT("maxValue"), OutStep.MaxDelta);
	Obj.TryGetNumberField(TEXT("blossomPetal"), OutStep.ExpectedBlossomPetal);
	Obj.TryGetNumberField(TEXT("sunlitMote"), OutStep.ExpectedSunlitMote);
	Obj.TryGetNumberField(TEXT("firefly"), OutStep.ExpectedFirefly);
	Obj.TryGetNumberField(TEXT("windGust"), OutStep.ExpectedWindGust);
	Obj.TryGetNumberField(TEXT("valleyMist"), OutStep.ExpectedValleyMist);
	Obj.TryGetNumberField(TEXT("rain"), OutStep.ExpectedRain);
	Obj.TryGetNumberField(TEXT("snow"), OutStep.ExpectedSnow);
	Obj.TryGetNumberField(TEXT("autumnLeaves"), OutStep.ExpectedAutumnLeaves);
	Obj.TryGetNumberField(TEXT("tolerance"), OutStep.Tolerance);
	Obj.TryGetStringField(TEXT("tab"), OutStep.TabName);
	Obj.TryGetStringField(TEXT("controlType"), OutStep.ControlType);
	Obj.TryGetStringField(TEXT("state"), OutStep.StateName);
	Obj.TryGetStringField(TEXT("cursor"), OutStep.CursorState);
	Obj.TryGetStringField(TEXT("routeId"), OutStep.RouteId);
	Obj.TryGetStringField(TEXT("subjectId"), OutStep.SubjectId);
	Obj.TryGetStringField(TEXT("requestedPreset"), OutStep.RequestedPreset);
	Obj.TryGetStringField(TEXT("expectedEffectivePreset"), OutStep.ExpectedEffectivePreset);
	Obj.TryGetStringField(TEXT("clipStem"), OutStep.ClipStem);
	if (!Obj.TryGetStringField(TEXT("parityBoard"), OutStep.ParityBoard))
	{
		Obj.TryGetStringField(TEXT("boardId"), OutStep.ParityBoard);
	}
	Obj.TryGetStringField(TEXT("boardFile"), OutStep.ParityBoardFile);
	Obj.TryGetNumberField(TEXT("fps"), OutStep.RecordFps);
	Obj.TryGetNumberField(TEXT("maxFrames"), OutStep.MaxFrames);
	Obj.TryGetNumberField(TEXT("stepSpeedCmPerSec"), OutStep.StepSpeedCmPerSec);
}

void ParseStepWaypoints(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	const TArray<TSharedPtr<FJsonValue>>* WaypointsArr = nullptr;
	if (!Obj.TryGetArrayField(TEXT("waypointsCm"), WaypointsArr) || !WaypointsArr)
	{
		return;
	}
	const int32 BoundedCount = FMath::Min(WaypointsArr->Num(), 256);
	OutStep.WaypointsCm.Reserve(BoundedCount);
	for (int32 Idx = 0; Idx < BoundedCount; ++Idx)
	{
		const TArray<TSharedPtr<FJsonValue>>* Pt = nullptr;
		if (!(*WaypointsArr)[Idx].IsValid() || !(*WaypointsArr)[Idx]->TryGetArray(Pt) || !Pt || Pt->Num() != 3)
		{
			continue;
		}
		double Px = 0.0, Py = 0.0, Pz = 0.0;
		const bool bValidNums = (*Pt)[0].IsValid() && (*Pt)[1].IsValid() && (*Pt)[2].IsValid() &&
		                        (*Pt)[0]->TryGetNumber(Px) && (*Pt)[1]->TryGetNumber(Py) && (*Pt)[2]->TryGetNumber(Pz);
		if (bValidNums && FMath::IsFinite(Px) && FMath::IsFinite(Py) && FMath::IsFinite(Pz))
		{
			OutStep.WaypointsCm.Add(FVector(Px, Py, Pz));
		}
	}
}

void ParseHardeningStepFields(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	OutStep.bHasSpeed = Obj.HasField(TEXT("speed"));
	OutStep.bHasMaxRescues = Obj.TryGetNumberField(TEXT("maxRescues"), OutStep.MaxRescues);
	OutStep.bHasMinValue = Obj.HasField(TEXT("minValue"));
	if (!Obj.TryGetBoolField(TEXT("requireGrounded"), OutStep.bRequireGrounded))
	{
		OutStep.bRequireGrounded = Obj.HasField(TEXT("flag")) ? OutStep.bFlag : true;
	}
}

/** The camera's defaults have nothing to do with a face. What the step leaves out is 0: open lids, straight ahead. */
void ParseResidentFaceFields(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	if (OutStep.Op != TEXT("resident_face"))
	{
		return;
	}
	OutStep.X = Obj.HasField(TEXT("x")) ? OutStep.X : 0.0;
	OutStep.YawDeg = Obj.HasField(TEXT("yaw")) ? OutStep.YawDeg : 0.0;
	OutStep.PitchDeg = Obj.HasField(TEXT("pitch")) ? OutStep.PitchDeg : 0.0;
}

// Keep an invalid step in the script so it fails an assertion instead of silently taking the previous picture.
int32 ReadResidentStepId(const FJsonObject& Obj, const TCHAR* Field, int32 Maximum)
{
	double Id = 0.0;
	const bool bValid = Obj.HasTypedField<EJson::Number>(Field) && Obj.TryGetNumberField(Field, Id) && Id > 0 &&
	                    Id <= Maximum && Id == FMath::TruncToDouble(Id);
	return bValid ? static_cast<int32>(Id) : INDEX_NONE;
}

bool ParseStepObject(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
{
	if (!Obj.TryGetStringField(TEXT("op"), OutStep.Op) || OutStep.Op.IsEmpty())
	{
		return false;
	}
	ParseStepCommonAndMotionFields(Obj, OutStep);
	ParseStepWeatherAndUiFields(Obj, OutStep);
	ParseStepWaypoints(Obj, OutStep);
	if (OutStep.Target.IsEmpty())
	{
		Obj.TryGetStringField(TEXT("window"), OutStep.Target);
	}
	const bool bIsOffscreenUiOp =
	    (OutStep.Op == TEXT("capture_ui_offscreen") || OutStep.Op == TEXT("ui_capture_offscreen"));
	if (bIsOffscreenUiOp && !Obj.HasField(TEXT("width")))
	{
		OutStep.Width = 3440;
		OutStep.Height = 1440;
	}
	ParseV014StepFields(Obj, OutStep);
	ParseHardeningStepFields(Obj, OutStep);
	ParseResidentFaceFields(Obj, OutStep);
	if (OutStep.Op == TEXT("resident_look"))
	{
		OutStep.LookId = ReadResidentStepId(Obj, TEXT("lookId"), FMurimResidentLooks::Count);
	}
	if (OutStep.Op == TEXT("capture_screenshot") && Obj.HasField(TEXT("residentId")))
	{
		OutStep.ResidentId = ReadResidentStepId(Obj, TEXT("residentId"), MAX_int32);
	}
	return true;
}

struct FScopedGrassCvarBoost
{
	IConsoleVariable* MaxCreateVar = nullptr;
	IConsoleVariable* MaxAsyncVar = nullptr;
	IConsoleVariable* UseStreamingMgrVar = nullptr;
	int32 PrevMaxCreate = 1;
	int32 PrevMaxAsync = 4;
	int32 PrevUseStreamingMgr = 1;

	FScopedGrassCvarBoost()
	{
		IConsoleManager& CM = IConsoleManager::Get();
		MaxCreateVar = CM.FindConsoleVariable(TEXT("grass.MaxCreatePerFrame"));
		MaxAsyncVar = CM.FindConsoleVariable(TEXT("grass.MaxAsyncTasks"));
		UseStreamingMgrVar = CM.FindConsoleVariable(TEXT("grass.UseStreamingManagerForCameras"));
		if (MaxCreateVar)
		{
			PrevMaxCreate = MaxCreateVar->GetInt();
			MaxCreateVar->Set(256, ECVF_SetByCode);
		}
		if (MaxAsyncVar)
		{
			PrevMaxAsync = MaxAsyncVar->GetInt();
			MaxAsyncVar->Set(64, ECVF_SetByCode);
		}
		if (UseStreamingMgrVar)
		{
			PrevUseStreamingMgr = UseStreamingMgrVar->GetInt();
			UseStreamingMgrVar->Set(0, ECVF_SetByCode);
		}
	}

	~FScopedGrassCvarBoost()
	{
		if (MaxCreateVar)
		{
			MaxCreateVar->Set(PrevMaxCreate, ECVF_SetByCode);
		}
		if (MaxAsyncVar)
		{
			MaxAsyncVar->Set(PrevMaxAsync, ECVF_SetByCode);
		}
		if (UseStreamingMgrVar)
		{
			UseStreamingMgrVar->Set(PrevUseStreamingMgr, ECVF_SetByCode);
		}
	}
};

void FlushLandscapeGrassAtCamera(UWorld* World, const AMurimPlayerController* PC, const AMurimGhostCamera* GhostCamera,
                                 bool bIsTeleport)
{
	if (!World || !World->IsGameWorld() || !FApp::CanEverRender())
	{
		return;
	}
	FVector CameraLoc = FVector::ZeroVector;
	bool bHasCamera = false;
	if (PC && PC->PlayerCameraManager)
	{
		CameraLoc = PC->PlayerCameraManager->GetCameraLocation();
		bHasCamera = true;
	}
	else if (GhostCamera)
	{
		const FMurimVec3& Pos = GhostCamera->GetPose().PositionCm;
		CameraLoc = FVector(Pos.X, Pos.Y, Pos.Z);
		bHasCamera = true;
	}
	if (!bHasCamera)
	{
		return;
	}

	World->ViewLocationsRenderedLastFrame.Reset();
	World->ViewLocationsRenderedLastFrame.Add(CameraLoc);
	if (bIsTeleport)
	{
		IStreamingManager::Get().AddViewInformation(CameraLoc, 1920.0f, 1920.0f, 1.0f, true, 0.25f, nullptr, World);
	}

	UClass* LandscapeSubClass = FindObject<UClass>(nullptr, TEXT("/Script/Landscape.LandscapeSubsystem"));
	UTickableWorldSubsystem* LandscapeTickable =
	    LandscapeSubClass ? Cast<UTickableWorldSubsystem>(World->GetSubsystemBase(LandscapeSubClass)) : nullptr;
	if (!LandscapeTickable)
	{
		return;
	}

	FScopedGrassCvarBoost CvarBoost;
	const int32 WarmupTicks = bIsTeleport ? 16 : 24;
	for (int32 TickIdx = 0; TickIdx < WarmupTicks; ++TickIdx)
	{
		LandscapeTickable->Tick(0.0f);
		if (!bIsTeleport && TickIdx + 1 < WarmupTicks)
		{
			FPlatformProcess::Sleep(0.002f);
		}
	}
}
} // namespace

void UMurimPlaytestHookSubsystem::ParseCommandLineFlags()
{
	const TCHAR* CmdLine = FCommandLine::Get();
	bDevLogEnabled = FParse::Param(CmdLine, TEXT("devlog"));

	UMurimUserSettings::ConfigurePlaytestIniFromCommandLine(CmdLine);

	int32 CliResX = 0;
	int32 CliResY = 0;
	if (FParse::Value(CmdLine, TEXT("ResX="), CliResX) && FParse::Value(CmdLine, TEXT("ResY="), CliResY) &&
	    CliResX > 0 && CliResY > 0)
	{
		ExpectedCaptureWidth = CliResX;
		ExpectedCaptureHeight = CliResY;
	}

	FString SeedStr;
	if (FParse::Value(CmdLine, TEXT("ForceSeed="), SeedStr))
	{
		uint64 ParsedSeed = 0;
		if (LexTryParseString(ParsedSeed, *SeedStr) && ParsedSeed > 0)
		{
			bHasForcedSeed = true;
			ForcedSeed = ParsedSeed;
			if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
			{
				TW->SetForcedSeed(ForcedSeed);
			}
		}
	}

	FString RunIdArg;
	if (FParse::Value(CmdLine, TEXT("PlaytestRunId="), RunIdArg) && !RunIdArg.IsEmpty())
	{
		PlaytestRunId = FPaths::GetCleanFilename(RunIdArg);
	}

	FString BatchArg;
	if (FParse::Value(CmdLine, TEXT("PlaytestBatch="), BatchArg) && !BatchArg.IsEmpty())
	{
		bool bBatchLoaded = false;
		if (BatchArg.Contains(TEXT(",")) && !BatchArg.EndsWith(TEXT(".json"), ESearchCase::IgnoreCase))
		{
			TArray<FString> SplitPaths;
			BatchArg.ParseIntoArray(SplitPaths, TEXT(","), true);
			bBatchLoaded = LoadPlaytestBatchList(SplitPaths);
		}
		else
		{
			bBatchLoaded = LoadPlaytestBatchFromFile(BatchArg);
		}
		if (!bBatchLoaded)
		{
			bScriptPassed = false;
			bAllBatchScriptsPassed = false;
			UE_LOG(LogMurimGame, Error, TEXT("PlaytestBatch '%s' failed to load; aborting with non-zero exit."),
			       *BatchArg);
			if (!GIsAutomationTesting)
			{
				FPlatformMisc::RequestExitWithStatus(false, 1);
			}
		}
		return;
	}

	FString ScriptRel;
	if (FParse::Value(CmdLine, TEXT("PlaytestScript="), ScriptRel))
	{
		if (!LoadPlaytestScriptFromFile(ScriptRel))
		{
			bScriptPassed = false;
			UE_LOG(LogMurimGame, Error, TEXT("PlaytestScript '%s' failed to load; aborting with non-zero exit."),
			       *ScriptRel);
			if (!GIsAutomationTesting)
			{
				FPlatformMisc::RequestExitWithStatus(false, 1);
			}
		}
	}
}

void UMurimPlaytestHookSubsystem::RegisterConsoleCommands()
{
	IConsoleManager& CM = IConsoleManager::Get();
	ConsoleCommands.Add(CM.RegisterConsoleCommand(
	    TEXT("Murim.ForceSeed"), TEXT("Overrides deterministic world seed (non-Shipping only)."),
	    FConsoleCommandWithArgsDelegate::CreateLambda(
	        [this](const TArray<FString>& Args)
	        {
		        uint64 Seed = 0;
		        if (Args.Num() >= 1 && LexTryParseString(Seed, *Args[0]) && Seed > 0)
		        {
			        bHasForcedSeed = true;
			        ForcedSeed = Seed;
			        if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
			        {
				        TW->SetForcedSeed(Seed);
			        }
		        }
	        }),
	    ECVF_Cheat));

	ConsoleCommands.Add(CM.RegisterConsoleCommand(TEXT("Murim.SetWeather"),
	                                              TEXT("Forces weather state 0..3 (non-Shipping only)."),
	                                              FConsoleCommandWithArgsDelegate::CreateLambda(
	                                                  [this](const TArray<FString>& Args)
	                                                  {
		                                                  int32 WIdx = 0;
		                                                  if (Args.Num() >= 1 && LexTryParseString(WIdx, *Args[0]))
		                                                  {
			                                                  if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
			                                                  {
				                                                  TW->ForceWeather(IntToWeather(WIdx), true);
			                                                  }
		                                                  }
	                                                  }),
	                                              ECVF_Cheat));
}

void UMurimPlaytestHookSubsystem::UnregisterConsoleCommands()
{
	IConsoleManager& CM = IConsoleManager::Get();
	for (IConsoleObject* Cmd : ConsoleCommands)
	{
		if (Cmd)
		{
			CM.UnregisterConsoleObject(Cmd, false);
		}
	}
	ConsoleCommands.Reset();
}

namespace
{
void ParseCliResolutionOrDefault(int32& OutWidth, int32& OutHeight)
{
	OutWidth = 1920;
	OutHeight = 1080;
	int32 CliResX = 0;
	int32 CliResY = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("ResX="), CliResX) &&
	    FParse::Value(FCommandLine::Get(), TEXT("ResY="), CliResY) && CliResX > 0 && CliResY > 0)
	{
		OutWidth = CliResX;
		OutHeight = CliResY;
	}
}

struct FScriptHeaderMeta
{
	FString CheckId;
	int32 Width = 1920;
	int32 Height = 1080;
	bool bIsCaptureScript = false;
	bool bDeterministicHeader = false;
	bool bEnforceEpicPreset = false;
};

FScriptHeaderMeta ParseScriptHeaderMetadata(const FJsonObject& Root, const FString& SafeRel, int32 DefaultW,
                                            int32 DefaultH)
{
	FScriptHeaderMeta Meta;
	Meta.Width = DefaultW;
	Meta.Height = DefaultH;
	Root.TryGetStringField(TEXT("id"), Meta.CheckId);
	if (Meta.CheckId.IsEmpty())
	{
		Meta.CheckId = FPaths::GetBaseFilename(SafeRel);
	}
	const TArray<TSharedPtr<FJsonValue>>* ResArr = nullptr;
	if (Root.TryGetArrayField(TEXT("resolution"), ResArr) && ResArr && ResArr->Num() == 2)
	{
		double WVal = 0.0;
		double HVal = 0.0;
		if ((*ResArr)[0].IsValid() && (*ResArr)[0]->TryGetNumber(WVal) && (*ResArr)[1].IsValid() &&
		    (*ResArr)[1]->TryGetNumber(HVal) && WVal >= 320.0 && HVal >= 240.0)
		{
			Meta.Width = FMath::RoundToInt(WVal);
			Meta.Height = FMath::RoundToInt(HVal);
		}
	}
	FString ScriptKind;
	Root.TryGetStringField(TEXT("kind"), ScriptKind);
	Meta.bIsCaptureScript = ScriptKind.Equals(TEXT("Capture"), ESearchCase::IgnoreCase);
	Root.TryGetBoolField(TEXT("deterministic"), Meta.bDeterministicHeader);
	Meta.bEnforceEpicPreset = Meta.bIsCaptureScript || Meta.CheckId == TEXT("PT-18");
	Root.TryGetBoolField(TEXT("enforceEpicPreset"), Meta.bEnforceEpicPreset);
	return Meta;
}

bool ParseScriptStepsArray(const FJsonObject& Root, TArray<FMurimPlaytestStep>& OutSteps)
{
	const TArray<TSharedPtr<FJsonValue>>* StepsArr = nullptr;
	if (!Root.TryGetArrayField(TEXT("steps"), StepsArr) || !StepsArr)
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Val : *StepsArr)
	{
		const TSharedPtr<FJsonObject>* StepObj = nullptr;
		if (Val.IsValid() && Val->TryGetObject(StepObj) && StepObj && StepObj->IsValid())
		{
			FMurimPlaytestStep Parsed;
			if (ParseStepObject(**StepObj, Parsed))
			{
				OutSteps.Add(Parsed);
			}
		}
	}
	return true;
}

bool ResolvePlaytestJsonPath(const FString& RawPath, FString& OutFullPath, FString& OutDisplayName)
{
	FString Candidate = RawPath.TrimStartAndEnd();
	if (Candidate.IsEmpty())
	{
		return false;
	}
	FPaths::NormalizeFilename(Candidate);

	const FString ProjectRoot = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
	const FString SavedRoot = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir());
	auto IsUnderAllowedRoot = [&ProjectRoot, &SavedRoot](const FString& FullPath) -> bool
	{ return FPaths::IsUnderDirectory(FullPath, ProjectRoot) || FPaths::IsUnderDirectory(FullPath, SavedRoot); };

	if (!FPaths::IsRelative(Candidate))
	{
		FString FullCandidate = FPaths::ConvertRelativePathToFull(Candidate);
		if (!FPaths::CollapseRelativeDirectories(FullCandidate))
		{
			return false;
		}
		OutFullPath = MoveTemp(FullCandidate);
		OutDisplayName = FPaths::GetCleanFilename(OutFullPath);
		return true;
	}

	// Check ProjectDir-relative paths first (e.g. "tests/playtest/PT-01.json", "Saved/Playtest/...").
	FString ProjectRelativeFull = FPaths::ConvertRelativePathToFull(ProjectRoot, Candidate);
	if (FPaths::CollapseRelativeDirectories(ProjectRelativeFull) && IsUnderAllowedRoot(ProjectRelativeFull))
	{
		OutFullPath = MoveTemp(ProjectRelativeFull);
		OutDisplayName = FPaths::GetCleanFilename(OutFullPath);
		return true;
	}

	// Also support engine BaseDir-relative paths (e.g. FPaths::ProjectSavedDir() starting with "../../../../../../").
	FString BaseDirRelativeFull = FPaths::ConvertRelativePathToFull(Candidate);
	if (FPaths::CollapseRelativeDirectories(BaseDirRelativeFull) && IsUnderAllowedRoot(BaseDirRelativeFull))
	{
		OutFullPath = MoveTemp(BaseDirRelativeFull);
		OutDisplayName = FPaths::GetCleanFilename(OutFullPath);
		return true;
	}

	return false;
}

bool LoadValidatedPlaytestJson(const FString& RawPath, const TCHAR* ContextLabel, FString& OutDisplayName,
                               TSharedPtr<FJsonObject>& OutRoot)
{
	FString FullPath;
	if (!ResolvePlaytestJsonPath(RawPath, FullPath, OutDisplayName))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s rejected invalid path: %s"), ContextLabel, *RawPath);
		return false;
	}

	FString Warning;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FullPath, OutDisplayName, OutRoot, Warning))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s failed to load (%s)."), ContextLabel, *Warning);
		return false;
	}
	return true;
}
bool TryConfigureViewDiagnostics(const TArray<FMurimPlaytestStep>& InSteps, UGameInstance* GameInstance,
                                 FPlaytestExtraState& Extra)
{
	const TCHAR* Cmd = FCommandLine::Get();
	const bool bNeutral = FParse::Param(Cmd, TEXT("MurimNeutral"));
	TOptional<float> FixedEV;
	FString RawEV;
	if (FParse::Value(Cmd, TEXT("-MurimFixedEV="), RawEV))
	{
		float Value = 0.0f;
		if (!RawEV.IsNumeric() || !LexTryParseString(Value, *RawEV) || !FMath::IsFinite(Value) ||
		    !FMath::IsWithinInclusive(Value, -10.0f, 20.0f))
		{
			UE_LOG(LogMurimGame, Error, TEXT("Invalid -MurimFixedEV, expected EV100 between -10 and 20."));
			return false;
		}
		FixedEV = Value;
	}
	const bool bChangesFog = InSteps.ContainsByPredicate(
	    [](const FMurimPlaytestStep& Step) { return Step.Op == TEXT("show_layer") && Step.Target == TEXT("fog"); });
	if (!bNeutral && !FixedEV.IsSet() && !bChangesFog)
	{
		return true;
	}
	const IConsoleVariable* DevShaders =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.CompileShadersForDevelopment"));
	if (!GEngine || !GEngine->ViewExtensions || (bNeutral && (!DevShaders || !DevShaders->GetInt())))
	{
		UE_LOG(LogMurimGame, Error, TEXT("Requested view diagnostics are unavailable in this build."));
		return false;
	}
	Extra.Diagnostics = FSceneViewExtensions::NewExtension<FMurimDiagnosticView>(GameInstance, FixedEV, bNeutral);
	return true;
}
} // namespace

void UMurimPlaytestHookSubsystem::ResetScriptRunState()
{
	ResetCaptureState();
	Steps.Reset();
	AssertionLogLines.Reset();
	CurrentStepIndex = 0;
	RemainingWaitFrames = 0;
	RemainingWaitSec = 0.0;
	PerfAccum = FMurimPerfAccum{};
	ActiveWindowAccum = FMurimPerfAccum{};
	bActivePerfWindow = false;
	ActivePerfWindowName.Reset();
	ActiveWindowStartRtFrames = 0;
	ActiveWindowStartRtSec = 0.0;
	RecordedPerfWindows.Reset();
	ResetRtCpuSampling(this);
	bHasLastOffscreenCaptureState = false;
	bOffscreenSceneFallbackForCapture = false;
	ResolutionSettleWaitFrames = 0;
	ConsecutiveSettledFrames = 0;
	LastObservedViewportSize = FIntPoint::ZeroValue;
	LastObservedBackbufferSize = FIntPoint::ZeroValue;
	RenderWaitPolls = 0;
	RenderWaitPostFlushFrames = 0;
	bRenderWaitTextureFlushed = false;
	bScriptRunning = false;
	bScriptPassed = true;
	bCursorHiddenForCapture = false;
	bScriptCursorHidden = true;
	bIsCaptureScript = false;
	bDeterministicCapture = false;
	bEnforceEpicPreset = false;
	bCaptureDeterminismInitialized = false;
	FramesSinceVisualOverride = 0;
	FPlaytestExtraState& Extra = GetExtraState(this);
	Extra.Reset();
	Extra.PerfWallAccum = MakeUnique<FMurimWallPerfAccum>();
	ParseCliResolutionOrDefault(ExpectedCaptureWidth, ExpectedCaptureHeight);
}

bool UMurimPlaytestHookSubsystem::LoadPlaytestScriptFromFile(const FString& RelativeOrTestPath)
{
	ResetScriptRunState();

	FString SafeDisplayName;
	TSharedPtr<FJsonObject> Root;
	if (!LoadValidatedPlaytestJson(RelativeOrTestPath, TEXT("Playtest script"), SafeDisplayName, Root))
	{
		return false;
	}

	const FScriptHeaderMeta HeaderMeta =
	    ParseScriptHeaderMetadata(*Root, SafeDisplayName, ExpectedCaptureWidth, ExpectedCaptureHeight);
	ScriptCheckId = HeaderMeta.CheckId;
	ExpectedCaptureWidth = HeaderMeta.Width;
	ExpectedCaptureHeight = HeaderMeta.Height;
	bIsCaptureScript = HeaderMeta.bIsCaptureScript;
	bDeterministicCapture = HeaderMeta.bIsCaptureScript || HeaderMeta.bDeterministicHeader;
	bEnforceEpicPreset = HeaderMeta.bEnforceEpicPreset;
	if (!ParseScriptStepsArray(*Root, Steps))
	{
		return false;
	}

	FPlaytestExtraState& Extra = GetExtraState(this);
	if (!TryConfigureViewDiagnostics(Steps, GetGameInstance(), Extra))
	{
		return false;
	}

	EnforceEpicCapturePreset(Extra, bEnforceEpicPreset);
	FramesSinceVisualOverride = 0;

	bScriptRunning = Steps.Num() > 0;
	if (bScriptRunning)
	{
		EnsureRtTrackerRegistered(this);
	}
	RemainingWaitFrames = bScriptRunning ? InitialWarmupFrames : 0;
	return bScriptRunning;
}

bool UMurimPlaytestHookSubsystem::LoadPlaytestBatchFromFile(const FString& BatchManifestPath)
{
	FString SafeDisplayName;
	TSharedPtr<FJsonObject> Root;
	if (!LoadValidatedPlaytestJson(BatchManifestPath, TEXT("Playtest batch manifest"), SafeDisplayName, Root))
	{
		return false;
	}
	int32 SchemaVer = 0;
	if (!Root->TryGetNumberField(TEXT("schemaVersion"), SchemaVer) || SchemaVer < 1)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Playtest batch manifest missing valid schemaVersion."));
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* ScriptsArr = nullptr;
	if (!Root->TryGetArrayField(TEXT("scripts"), ScriptsArr) || !ScriptsArr)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Playtest batch manifest missing scripts array."));
		return false;
	}
	TArray<FString> ScriptPaths;
	ScriptPaths.Reserve(ScriptsArr->Num());
	for (const TSharedPtr<FJsonValue>& Val : *ScriptsArr)
	{
		FString ItemPath;
		if (Val.IsValid() && Val->TryGetString(ItemPath) && !ItemPath.IsEmpty())
		{
			ScriptPaths.Add(ItemPath);
		}
	}
	return LoadPlaytestBatchList(ScriptPaths);
}

bool UMurimPlaytestHookSubsystem::LoadPlaytestBatchList(const TArray<FString>& ScriptPaths)
{
	BatchScriptQueue.Reset();
	BatchScriptQueue.Reserve(ScriptPaths.Num());
	for (const FString& RawPath : ScriptPaths)
	{
		const FString Trimmed = RawPath.TrimStartAndEnd();
		if (!Trimmed.IsEmpty())
		{
			BatchScriptQueue.Add(Trimmed);
		}
	}
	BatchScriptIndex = 0;
	CompletedBatchScripts = 0;
	bAllBatchScriptsPassed = true;
	if (BatchScriptQueue.IsEmpty())
	{
		bBatchModeActive = false;
		return false;
	}
	bBatchModeActive = true;
	return AdvanceToNextBatchScript();
}

bool UMurimPlaytestHookSubsystem::HasNextBatchScript() const
{
	return bBatchModeActive && BatchScriptIndex < BatchScriptQueue.Num();
}

void UMurimPlaytestHookSubsystem::ResetSessionForNextBatchScript()
{
	bHasLastOffscreenCaptureState = false;
	if (AMurimPlayerController* PC = ResolvePlayerController())
	{
		PC->InjectSyntheticKeyAxis(0, 0, 0, false, false);
		PC->ClearHeldInputs();
	}
	GetExtraState(this).HeroWatchdog.Reset();
	RestoreDiagnosticOverrides();
	if (AMurimGameMode* GM = ResolveGameMode())
	{
		GM->ReturnToTitle();
	}
	if (AMurimGhostCamera* GhostCamera = ResolveGhostCamera())
	{
		GhostCamera->ResetCameraMotion();
	}
	if (bHasForcedSeed)
	{
		if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
		{
			TW->SetForcedSeed(ForcedSeed);
		}
	}
}

namespace
{
void RestoreHeadlessWeatherDiagnostics(UMurimTimeWeatherSubsystem* TW)
{
	if (!TW)
	{
		return;
	}
	TW->SetLampTestWeights(TOptional<float>(), TOptional<float>());
	for (const FName& Tag : {MurimSceneTags::RainVfx, MurimSceneTags::SnowVfx})
	{
		if (UNiagaraComponent* const Sprites = TW->GetBoundVfxComponent(Tag))
		{
			Sprites->SetHiddenInGame(false);
		}
	}
}
bool AreDiagnosticViewportFlagsAltered(const UGameViewportClient* Viewport)
{
	return Viewport && (!Viewport->EngineShowFlags.Fog || !Viewport->EngineShowFlags.Atmosphere ||
	                    !Viewport->EngineShowFlags.Bloom || !Viewport->EngineShowFlags.DirectionalLights ||
	                    !Viewport->EngineShowFlags.PointLights || !Viewport->EngineShowFlags.SpotLights ||
	                    !Viewport->EngineShowFlags.RectLights);
}
} // namespace

void UMurimPlaytestHookSubsystem::RestoreDiagnosticOverrides()
{
	MurimResidentDev::Reset();
	UGameViewportClient* const Viewport = GEngine ? GEngine->GameViewport : nullptr;
	if (bDiagnosticLayersAltered || AreDiagnosticViewportFlagsAltered(Viewport))
	{
		ShowDiagnosticLayer(TEXT("fog"), true);
		ShowDiagnosticLayer(TEXT("bloom"), true);
		ShowDiagnosticLayer(TEXT("sun_and_moon"), true);
		ShowDiagnosticLayer(TEXT("urban_lights"), true);
		ShowDiagnosticLayer(TEXT("weather_sprites"), true);
		ShowDiagnosticLayer(TEXT("force_lamps"), false);
		ShowDiagnosticLayer(TEXT("lamp_emission"), true);
		ShowDiagnosticLayer(TEXT("lamp_spill"), true);
		if (Viewport)
		{
			Viewport->EngineShowFlags.SetRectLights(true);
			Viewport->EngineShowFlags.SetAtmosphere(true);
		}
		else
		{
			RestoreHeadlessWeatherDiagnostics(ResolveTimeWeather());
		}
		bDiagnosticLayersAltered = false;
	}
	if (bEngineMessagesAltered)
	{
		GAreScreenMessagesEnabled = bSavedEngineMessagesEnabled;
		bEngineMessagesAltered = false;
		bSavedEngineMessagesEnabled = true;
	}
	FMurimPlaytestStep ClearStep;
	ClearStep.bFlag = false;
	if (!ScaleFigureParts.IsEmpty())
	{
		PlaceScaleFigure(ClearStep);
	}
	if (ShadowStaff.IsValid() || StaffLiftCm != 0)
	{
		PlaceShadowStaff(ClearStep);
		StaffLiftCm = 0;
	}
}

bool UMurimPlaytestHookSubsystem::AdvanceToNextBatchScript()
{
	while (BatchScriptIndex < BatchScriptQueue.Num())
	{
		const FString NextPath = BatchScriptQueue[BatchScriptIndex++];
		if (LoadPlaytestScriptFromFile(NextPath))
		{
			return true;
		}
		bAllBatchScriptsPassed = false;
		UE_LOG(LogMurimGame, Warning, TEXT("Playtest batch skipped unreadable script: %s"), *NextPath);
	}
	bBatchModeActive = false;
	return false;
}

void UMurimPlaytestHookSubsystem::SetUiHookHandler(FMurimPlaytestUiHook InHandler)
{
	UiHookHandler = MoveTemp(InHandler);
}

void UMurimPlaytestHookSubsystem::ClearUiHookHandler()
{
	UiHookHandler.Unbind();
}

int32 UMurimPlaytestHookSubsystem::GetHeroStuckEventCount() const
{
	const FPlaytestExtraState* Extra = GetExtraStateRegistry().Find(this);
	return Extra ? Extra->HeroWatchdog.StuckEventCount : 0;
}

int32 UMurimPlaytestHookSubsystem::GetLastMissingMaterialCount() const
{
	const FPlaytestExtraState* Extra = GetExtraStateRegistry().Find(this);
	return Extra ? Extra->LastMissingMaterialCount : -1;
}

namespace
{
struct FMurimPerfSampleValues
{
	double FrameMs = 0.0;
	double DeltaSec = 0.0;
	double GameThreadMs = 0.0;
	double RenderThreadMs = 0.0;
	double GpuMs = 0.0;
	int32 DrawCalls = 0;
	double TexVramMiB = 0.0;
	double NonStreamingMiB = 0.0;
	double RenderTargetMiB = 0.0;
};

template <typename TAccum> void RecordSampleIntoAccum(TAccum& Accum, const FMurimPerfSampleValues& Sample)
{
	Accum.TotalElapsedSec += Sample.DeltaSec;
	Accum.TotalGameThreadMs += Sample.GameThreadMs;
	Accum.TotalRenderThreadMs += Sample.RenderThreadMs;
	Accum.TotalGpuMs += Sample.GpuMs;
	Accum.PeakFrameMs = FMath::Max(Accum.PeakFrameMs, Sample.FrameMs);
	Accum.PeakDrawCalls = FMath::Max(Accum.PeakDrawCalls, Sample.DrawCalls);
	Accum.PeakTextureVramMiB = FMath::Max(Accum.PeakTextureVramMiB, Sample.TexVramMiB);
	Accum.PeakNonStreamingVramMiB = FMath::Max(Accum.PeakNonStreamingVramMiB, Sample.NonStreamingMiB);
	Accum.PeakRenderTargetMiB = FMath::Max(Accum.PeakRenderTargetMiB, Sample.RenderTargetMiB);
	if (Sample.FrameMs > 0.0 && FMath::IsFinite(Sample.FrameMs))
	{
		++Accum.ValidFrameSampleCount;
	}
	if (Sample.GpuMs > 0.0 && FMath::IsFinite(Sample.GpuMs))
	{
		++Accum.ValidGpuSampleCount;
	}
	Accum.FrameMsSamples[Accum.SampleWriteIndex] = Sample.FrameMs;
	Accum.SampleWriteIndex = (Accum.SampleWriteIndex + 1) % TAccum::MaxPerfSamples;
	if (Accum.StoredSampleCount < TAccum::MaxPerfSamples)
	{
		++Accum.StoredSampleCount;
	}
	++Accum.FrameCount;
}
void RecordWallAndMemorySamples(FPlaytestExtraState& Extra, bool bActiveWindow, double AssetVramMiB, double PureRtMiB)
{
	const double NowWallSec = FPlatformTime::Seconds();
	if (Extra.PerfWallAccum)
	{
		Extra.PerfWallAccum->RecordWallTick(NowWallSec);
	}
	if (bActiveWindow && Extra.ActiveWindowWallAccum)
	{
		Extra.ActiveWindowWallAccum->RecordWallTick(NowWallSec);
	}
	const bool bNeedPerfMem = Extra.PerfWallAccum && Extra.PerfWallAccum->ShouldSampleMemory(NowWallSec);
	const bool bNeedWinMem =
	    bActiveWindow && Extra.ActiveWindowWallAccum && Extra.ActiveWindowWallAccum->ShouldSampleMemory(NowWallSec);
	if (!bNeedPerfMem && !bNeedWinMem)
	{
		return;
	}
	const UMurimPlaytestHookSubsystem::FMurimMemorySample Mem =
	    MurimPlaytestTelemetry::SampleCurrentProcessMemory(AssetVramMiB, PureRtMiB);
	if (bNeedPerfMem)
	{
		Extra.PerfWallAccum->RecordMemorySample(NowWallSec, Mem);
	}
	if (bNeedWinMem)
	{
		Extra.ActiveWindowWallAccum->RecordMemorySample(NowWallSec, Mem);
	}
}

void SampleMemoryNowIntoAccum(FMurimWallPerfAccum* Accum, double CachedRvtMiB)
{
	if (!Accum)
	{
		return;
	}
	const FMurimTextureMemSnapshot TexSnap = QueryTextureAndRtMemSnapshot();
	const double PureRtMiB = FMath::Max(0.0, TexSnap.RenderTargetPoolMiB - CachedRvtMiB);
	const UMurimPlaytestHookSubsystem::FMurimMemorySample Mem =
	    MurimPlaytestTelemetry::SampleCurrentProcessMemory(TexSnap.TotalTextureMiB, PureRtMiB);
	Accum->RecordMemorySample(FPlatformTime::Seconds(), Mem);
}

bool ShouldResetWallAnchorAfterStepOp(const FString& Op)
{
	static const TCHAR* const StallOps[] = {
	    TEXT("capture_screenshot"),   TEXT("capture_motion_pair"), TEXT("capture_ui_offscreen"),
	    TEXT("ui_capture_offscreen"), TEXT("capture_parity_board"), TEXT("set_camera_pose"),
	    TEXT("start_session"),        TEXT("set_resolution"),       TEXT("ui_set_graphics_preset"),
	    TEXT("wait_ready"),           TEXT("audit_materials"),      TEXT("sample_telemetry"),
	    TEXT("perf_window_begin"),    TEXT("begin_perf_window"),    TEXT("perf_window_end"),
	    TEXT("end_perf_window"),      TEXT("reset_soak_baseline"),  TEXT("measure_air"),
	    TEXT("wait_frames"),          TEXT("exec_console"),
	};
	for (const TCHAR* StallOp : StallOps)
	{
		if (Op == StallOp)
		{
			return true;
		}
	}
	return false;
}
} // namespace

void UMurimPlaytestHookSubsystem::ResetWallPerfAnchors()
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Extra.PerfWallAccum)
	{
		Extra.PerfWallAccum->ResetWallAnchor();
	}
	if (Extra.ActiveWindowWallAccum)
	{
		Extra.ActiveWindowWallAccum->ResetWallAnchor();
	}
}

void UMurimPlaytestHookSubsystem::UpdateHeroWatchdog()
{
	const AMurimGameMode* GM = ResolveGameMode();
	const AMurimHeroCharacter* Hero =
	    (GM && GM->GetSessionState() == EMurimGameSessionState::LiveCity && GM->IsHeroActive()) ? GM->GetHero()
	                                                                                            : nullptr;
	const bool bHeroLive = (Hero != nullptr);
	const FVector Feet = bHeroLive ? Hero->GetFeetCm() : FVector::ZeroVector;
	FPlaytestExtraState& Extra = GetExtraState(this);
	const double NowSec = bHeroLive ? Hero->GetWorld()->GetTimeSeconds() : 0.0;
	if (Extra.HeroWatchdog.Update(NowSec, bHeroLive, Feet))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Playtest hero stuck detected (count=%d, pos=(%.1f,%.1f,%.1f))"),
		       Extra.HeroWatchdog.StuckEventCount, Feet.X, Feet.Y, Feet.Z);
	}
}

void UMurimPlaytestHookSubsystem::RecordPerfSample(float DeltaTime)
{
	if (CurrentStepIndex <= 0)
	{
		return;
	}
	const uint32 RawGpuCycles = RHIGetGPUFrameCycles();
	const FMurimTextureMemSnapshot TexSnap = QueryTextureAndRtMemSnapshot();
	const double PureRtMiB = FMath::Max(0.0, TexSnap.RenderTargetPoolMiB - CachedRvtPoolAllocatedMiB);
	FMurimPerfSampleValues Sample;
	Sample.FrameMs = static_cast<double>(DeltaTime) * 1000.0;
	Sample.DeltaSec = static_cast<double>(DeltaTime);
	Sample.GameThreadMs = CyclesToValidMs(GGameThreadTime);
	Sample.RenderThreadMs = CyclesToValidMs(GRenderThreadTime);
	Sample.GpuMs = CyclesToValidMs(RawGpuCycles);
	Sample.DrawCalls = GNumDrawCallsRHI[0];
	Sample.TexVramMiB = TexSnap.TotalTextureMiB;
	Sample.NonStreamingMiB = TexSnap.NonStreamingMiB;
	Sample.RenderTargetMiB = PureRtMiB;
	if (GIsThreadedRendering)
	{
		EnqueueRtFrameSample(this);
	}
	RecordSampleIntoAccum(PerfAccum, Sample);
	if (bActivePerfWindow)
	{
		RecordSampleIntoAccum(ActiveWindowAccum, Sample);
	}
	RecordWallAndMemorySamples(GetExtraState(this), bActivePerfWindow, TexSnap.TotalTextureMiB, PureRtMiB);
}

bool UMurimPlaytestHookSubsystem::AdvancePrecipitationSettleOrMotionPair()
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Extra.bWaitingPrecipitationSettle)
	{
		Extra.bWaitingPrecipitationSettle = false;
		Extra.bPrecipitationSettledForPose = true;
		if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
		{
			TW->ForceClockState(Extra.SavedYear, Extra.SavedSeason, Extra.SavedDay, Extra.SavedTickInDay);
			TW->ForceWeather(Extra.LockedForcedWeather, true);
			TW->SetPaused(Extra.bSavedWasPaused);
		}
		RemainingWaitFrames = FMath::Max(RemainingWaitFrames, 2);
		return true;
	}
	if (!bMotionPairPendingSecondCapture)
	{
		return false;
	}
	bMotionPairPendingSecondCapture = false;
	const FString SecondPath = MoveTemp(PendingMotionPairSecondPath);
	PendingMotionPairSecondPath.Reset();
	if (bOffscreenSceneFallbackForCapture)
	{
		if (!CaptureSceneAndUiOffscreenToPng(SecondPath, ExpectedCaptureWidth, ExpectedCaptureHeight))
		{
			RecordAssertionResult(FPaths::GetCleanFilename(SecondPath), false,
			                      TEXT("offscreen fallback motion-pair capture failed"));
		}
	}
	else
	{
		RequestPlaytestScreenshot(SecondPath);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::AdvancePrePerfWaits()
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (UpdateScreenshotWait())
	{
		ResetWallPerfAnchors();
		Extra.HeroWatchdog.ResetAnchor();
		return true;
	}
	UpdateHeroWatchdog();
	if (RemainingWaitFrames > 0)
	{
		--RemainingWaitFrames;
		ResetWallPerfAnchors();
		if (bContinuousRecordingActive)
		{
			CaptureContinuousRecordingFrame(ResolveTimeWeather());
		}
		return true;
	}
	if (bMotionPairPendingWait)
	{
		bMotionPairPendingWait = false;
		bMotionPairPendingSecondCapture = true;
		RemainingWaitSec = PendingMotionPairDurationSec;
		ResetWallPerfAnchors();
		return true;
	}
	return false;
}

void UMurimPlaytestHookSubsystem::AdvanceScript(float DeltaTime)
{
	if (!bScriptRunning)
	{
		return;
	}
	if (bScriptCursorHidden && !bCursorHiddenForCapture)
	{
		ApplyCaptureCursorHidden(true);
	}
	++FramesSinceVisualOverride;
	if (bDeterministicCapture && !bCaptureDeterminismInitialized)
	{
		InitializeDeterministicCaptureState();
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
	{
		Extra.ObserveWeather(*TW);
	}
	EnforceEpicCapturePreset(Extra, bEnforceEpicPreset);
	if (AdvancePrePerfWaits())
	{
		return;
	}

	RecordPerfSample(DeltaTime);
	if (RemainingWaitSec > 0.0)
	{
		RemainingWaitSec -= static_cast<double>(DeltaTime);
		if (bContinuousRecordingActive && !bMotionPairPendingSecondCapture && !Extra.bWaitingPrecipitationSettle)
		{
			CaptureContinuousRecordingFrame(ResolveTimeWeather());
		}
		return;
	}
	if (AdvancePrecipitationSettleOrMotionPair())
	{
		ResetWallPerfAnchors();
		return;
	}
	if (AdvanceContinuousRecordingAndRoute(DeltaTime, ResolveGhostCamera(), ResolveTimeWeather()))
	{
		return;
	}

	ExecuteCurrentStep();
}

namespace
{
bool IsCrossingsCityWorld(const UWorld* World)
{
	return World && World->IsGameWorld() &&
	       UWorld::RemovePIEPrefix(World->GetMapName()) == FPaths::GetBaseFilename(MurimAssetPaths::CrossingsMap);
}

bool QueryNaniteAsyncBusy(bool bCity)
{
	if (!bCity || GUsingNullRHI)
	{
		return false;
	}
	if (GIsThreadedRendering && IsInGameThread())
	{
		bool bBusy = false;
		ENQUEUE_RENDER_COMMAND(MurimQueryNaniteAsyncBusy)
		([&bBusy](FRHICommandListImmediate&)
		 {
			 bBusy = Nanite::GStreamingManager.IsInitialized() && Nanite::GStreamingManager.IsAsyncUpdateInProgress();
		 });
		FlushRenderingCommands();
		return bBusy;
	}
	return Nanite::GStreamingManager.IsInitialized() && Nanite::GStreamingManager.IsAsyncUpdateInProgress();
}

int32 QueryWantingTextures()
{
	if (GUsingNullRHI || !GEngine || IStreamingManager::HasShutdown())
	{
		return 0;
	}
	const FStreamingManagerCollection& Streaming = IStreamingManager::Get();
	return Streaming.IsTextureStreamingEnabled() ? Streaming.GetTextureStreamingManager().GetNumWantingResources() : 0;
}

struct FRenderAssetReadiness
{
	bool bCity = false;
	bool bShaders = false;
	uint32 Pipelines = 0;
	int32 Meshes = 0;
	int32 CompilingTextures = 0;
	int32 Fields = 0;
	int32 Cards = 0;
	bool bNaniteBusy = false;

	bool IsBusy() const
	{
		return bShaders || Pipelines > 0 || Meshes > 0 || CompilingTextures > 0 || Fields > 0 || Cards > 0 || bNaniteBusy;
	}
};

FRenderAssetReadiness QueryRenderAssetReadiness(const UWorld* World)
{
	FRenderAssetReadiness State;
	State.bCity = IsCrossingsCityWorld(World);
	State.bShaders = GShaderCompilingManager && GShaderCompilingManager->IsCompiling();
	State.Pipelines = PipelineStateCache::NumActivePrecacheRequests();
#if WITH_EDITOR
	State.CompilingTextures = FTextureCompilingManager::Get().GetNumRemainingTextures();
	if (State.bCity)
	{
		State.Meshes = FStaticMeshCompilingManager::Get().GetNumRemainingMeshes();
		State.Fields = GDistanceFieldAsyncQueue ? GDistanceFieldAsyncQueue->GetNumOutstandingTasks() : 0;
		State.Cards = GCardRepresentationAsyncQueue ? GCardRepresentationAsyncQueue->GetNumOutstandingTasks() : 0;
	}
#endif
	if (!State.IsBusy())
	{
		State.bNaniteBusy = QueryNaniteAsyncBusy(State.bCity);
	}
	return State;
}

bool CanFlushCityTextures(bool bCity, int32 WantingTextures, bool bAlreadyFlushed)
{
	return bCity && !GUsingNullRHI && WantingTextures > 0 && !bAlreadyFlushed && !IStreamingManager::HasShutdown();
}

FString FormatRenderAssetState(const FRenderAssetReadiness& State, int32 WantingTextures)
{
	return FString::Printf(TEXT("shaders %d, pipelines %u, meshes %d, texbuild %d, fields %d, cards %d, nanite %d, textures %d"),
	                       State.bShaders, State.Pipelines, State.Meshes, State.CompilingTextures, State.Fields,
	                       State.Cards, State.bNaniteBusy, WantingTextures);
}
} // namespace

bool UMurimPlaytestHookSubsystem::WaitForRenderAssets()
{
	// Wait through editor builds (including async texture compiles), Nanite async updates, and a bounded texture flush.
	constexpr int32 PollFrames = 15;
	constexpr int32 MaxPolls = 400;
	constexpr int32 FramesAfterReady = 45;
	constexpr int32 PostFlushSettleTicks = 2;
	if (RenderWaitPostFlushFrames > 0)
	{
		--RenderWaitPostFlushFrames;
		return true;
	}
	const FRenderAssetReadiness State = QueryRenderAssetReadiness(GetWorld());
	const bool bCompiling = State.IsBusy();
	if (bCompiling && RenderWaitPolls < MaxPolls)
	{
		if (RenderWaitPolls % 40 == 0)
		{
			UE_LOG(LogMurimGame, Log, TEXT("Waiting for render data: %s"),
			       *FormatRenderAssetState(State, QueryWantingTextures()));
		}
		++RenderWaitPolls;
		RemainingWaitFrames = PollFrames;
		return true;
	}
	const int32 WantingTextures = QueryWantingTextures();
	if (bCompiling)
	{
		RecordAssertionResult(TEXT("wait_ready"), false,
		                      TEXT("At the wait limit: ") + FormatRenderAssetState(State, WantingTextures));
	}
	else if (CanFlushCityTextures(State.bCity, WantingTextures, bRenderWaitTextureFlushed))
	{
		bRenderWaitTextureFlushed = true;
		static_cast<IStreamingManager&>(IStreamingManager::Get()).StreamAllResources(2.0f);
		RenderWaitPostFlushFrames = PostFlushSettleTicks - 1;
		return true;
	}
	const bool bWaited = RenderWaitPolls > 0;
	RenderWaitPolls = 0;
	if (bWaited && !bCompiling)
	{
		RemainingWaitFrames = FramesAfterReady;
		return true;
	}
	bRenderWaitTextureFlushed = false;
	RenderWaitPostFlushFrames = 0;
	if (State.bCity && !bCompiling)
	{
		UE_LOG(LogMurimGame, Log,
		       TEXT("Crossings ready: shaders 0, pipelines 0, meshes 0, fields 0, cards 0, nanite 0, textures %d"),
		       WantingTextures);
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::ShouldWaitBeforeStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("wait_ready"))
	{
		FString Absent; // Whoever is still on the way comes in now. The resident steps judge who is missing
		MurimResidentDev::HasWholeCast(GetWorld(), Absent);
		return WaitForRenderAssets();
	}
	if (Step.Op != TEXT("capture_screenshot") && Step.Op != TEXT("capture_motion_pair"))
	{
		return false;
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	AMurimGameMode* GM = ResolveGameMode();
	UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather();
	if (Step.Op == TEXT("capture_screenshot") && Extra.bHasLockedForcedWeather &&
	    (Extra.LockedForcedWeather == EMurimWeatherState::Rain ||
	     Extra.LockedForcedWeather == EMurimWeatherState::Snow) &&
	    !Extra.bPrecipitationSettledForPose && GM && GM->GetSessionState() == EMurimGameSessionState::LiveCity && TW)
	{
		Extra.bSavedWasPaused = TW->IsPaused();
		Extra.SavedYear = TW->GetYear();
		Extra.SavedSeason = TW->GetSeason();
		Extra.SavedDay = TW->GetDayOfSeason();
		Extra.SavedTickInDay = TW->GetTickInDay();
		Extra.bWaitingPrecipitationSettle = true;
		TW->SetPaused(false);
		TW->ForceWeather(Extra.LockedForcedWeather, true);
		RemainingWaitSec = 1.5;
		return true;
	}
	if (EnsureModalCursorPreviewState(GetWorld(), GM, Extra, ExpectedCaptureWidth, ExpectedCaptureHeight))
	{
		RemainingWaitFrames = FMath::Max(RemainingWaitFrames, 2);
		return true;
	}
	if (FramesSinceVisualOverride < MinPostOverrideCaptureFrames)
	{
		RemainingWaitFrames = MinPostOverrideCaptureFrames - FramesSinceVisualOverride;
		return true;
	}
	if (!EnsureCaptureResolutionSettled())
	{
		RemainingWaitFrames = 1;
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::ConsumeWaitStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("wait_ready"))
	{
		return true;
	}
	if (Step.Op == TEXT("wait_frames"))
	{
		RemainingWaitFrames = FMath::Max(0, Step.WaitFrames);
		RemainingWaitSec = 0.0;
		return true;
	}
	if (Step.Op == TEXT("wait_seconds"))
	{
		RemainingWaitFrames = 0;
		RemainingWaitSec = FMath::Max(0.0, Step.DurationSec);
		return true;
	}
	return false;
}

void UMurimPlaytestHookSubsystem::ExecuteCurrentStep()
{
	while (bScriptRunning && CurrentStepIndex < Steps.Num())
	{
		const FMurimPlaytestStep& Step = Steps[CurrentStepIndex];
		if (ShouldWaitBeforeStep(Step))
		{
			ResetWallPerfAnchors();
			return;
		}
		++CurrentStepIndex;
		if (ConsumeWaitStep(Step))
		{
			if (Step.Op != TEXT("wait_seconds"))
			{
				ResetWallPerfAnchors();
			}
			return;
		}
		DispatchStep(Step);
		if (ShouldResetWallAnchorAfterStepOp(Step.Op))
		{
			ResetWallPerfAnchors();
		}
		if (RemainingWaitFrames > 0 || RemainingWaitSec > 0.0 || bWaitingForScreenshot || bMotionPairPendingWait ||
		    bMotionPairPendingSecondCapture || bRouteFollowingActive)
		{
			return;
		}
	}

	if (bScriptRunning && CurrentStepIndex >= Steps.Num())
	{
		FinalizeScriptRun(bScriptPassed);
	}
}

void UMurimPlaytestHookSubsystem::UpdateCursorPreviewTracking(const FString& Op)
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Op == TEXT("ui_show_cursor_preview"))
	{
		Extra.bExplicitCursorOverride = true;
		return;
	}
	if (Op == TEXT("ui_set_control_preview_state"))
	{
		Extra.bInControlStatePreview = true;
		return;
	}
	if (Op == TEXT("ui_open_settings") || Op == TEXT("ui_open_pass_time") || Op == TEXT("ui_click") ||
	    Op == TEXT("ui_close_settings"))
	{
		Extra.bExplicitCursorOverride = false;
		Extra.bInControlStatePreview = false;
	}
}

bool UMurimPlaytestHookSubsystem::DispatchStep(const FMurimPlaytestStep& Step)
{
	AMurimGameMode* GM = ResolveGameMode();
	AMurimPlayerController* PC = ResolvePlayerController();
	AMurimGhostCamera* GhostCamera = ResolveGhostCamera();
	UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather();

	if (Step.Op == TEXT("assert_ui"))
	{
		const bool bPass = UiHookHandler.IsBound() && UiHookHandler.Execute(Step);
		RecordAssertionResult(Step.Target, bPass, bPass ? TEXT("ok") : TEXT("ui assertion failed"));
		return true;
	}
	UpdateCursorPreviewTracking(Step.Op);
	if (Step.Op == TEXT("ui_show_cursor_preview"))
	{
		FPlaytestExtraState& Extra = GetExtraState(this);
		Extra.ExplicitCursorPosPx = FVector2D(Step.X > 0.0 ? Step.X : 640.0, Step.Y > 0.0 ? Step.Y : 360.0);
		Extra.bHasExplicitCursorPos = true;
	}
	if (UiHookHandler.IsBound() && UiHookHandler.Execute(Step))
	{
		return true;
	}
	if (DispatchSessionStep(Step, GM) || DispatchClockStep(Step, TW))
	{
		return true;
	}
	if (DispatchCameraStep(Step, GhostCamera) || DispatchInputStep(Step, PC))
	{
		return true;
	}
	if (DispatchAssertStep(Step, GM, GhostCamera, TW))
	{
		return true;
	}
	if (DispatchEvidenceStep(Step, GhostCamera, TW))
	{
		return true;
	}
	return DispatchArtifactStep(Step);
}

namespace
{
void ResetModalPreviewFlags(FPlaytestExtraState& Extra)
{
	Extra.bExplicitCursorOverride = false;
	Extra.bInControlStatePreview = false;
}

/** Gives the running session to the "hero" or to the free "inspection" camera. The title belongs to neither. */
bool ChoosePlayMode(AMurimGameMode& Mode, const FString& Target)
{
	const bool bHero = Target == TEXT("hero");
	if (!bHero && Target != TEXT("inspection"))
	{
		return false;
	}
	Mode.SetPlayMode(bHero ? EMurimPlayMode::Hero : EMurimPlayMode::Inspection);
	return Mode.IsHeroActive() == bHero;
}
} // namespace

bool UMurimPlaytestHookSubsystem::DispatchModalSessionStep(const FMurimPlaytestStep& Step, AMurimGameMode& GM)
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Step.Op == TEXT("open_pause_menu") || Step.Op == TEXT("close_pause_menu"))
	{
		ResetModalPreviewFlags(Extra);
		if (Step.Op == TEXT("open_pause_menu"))
		{
			GM.OpenPauseMenu();
		}
		else
		{
			GM.ClosePauseMenu();
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("open_settings_modal"))
	{
		ResetModalPreviewFlags(Extra);
		const bool bFromTitle = (GM.GetSessionState() == EMurimGameSessionState::TitleScreen);
		GM.OpenSettingsModal(bFromTitle ? EMurimModalCaller::TitleScreen : EMurimModalCaller::PauseMenu);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("close_settings_modal"))
	{
		ResetModalPreviewFlags(Extra);
		GM.CloseSettingsModal();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("open_pass_time") || Step.Op == TEXT("close_pass_time"))
	{
		ResetModalPreviewFlags(Extra);
		if (Step.Op == TEXT("open_pass_time"))
		{
			GM.OpenPassTimeModal();
		}
		else
		{
			GM.ClosePassTimeModal();
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchSessionStep(const FMurimPlaytestStep& Step, AMurimGameMode* GM)
{
	if (!GM)
	{
		return false;
	}
	if (DispatchModalSessionStep(Step, *GM))
	{
		return true;
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Step.Op == TEXT("start_session"))
	{
		SeedDeterministicCaptureRng();
		Extra.bHasLockedForcedWeather = false;
		Extra.bPrecipitationSettledForPose = false;
		Extra.WeatherHistory.Reset();
		Extra.bWeatherHistoryTruncated = false;
		ResetModalPreviewFlags(Extra);
		GM->SetPlayMode(EMurimPlayMode::Inspection);
		GM->StartNewSession();
		if (bDeterministicCapture)
		{
			ResetNiagaraDeterminism(true);
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("set_play_mode"))
	{
		RecordAssertionResult(Step.Op, ChoosePlayMode(*GM, Step.Target), Step.Target);
		Extra.bPrecipitationSettledForPose = false;
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("return_to_title") || Step.Op == TEXT("toggle_hud"))
	{
		if (Step.Op == TEXT("return_to_title"))
		{
			ResetModalPreviewFlags(Extra);
			GM->ReturnToTitle();
		}
		else
		{
			GM->ToggleHudVisibility();
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("quit_app"))
	{
		FinishMotionPngQueue(false);
		if (HasNextBatchScript())
		{
			CurrentStepIndex = Steps.Num();
		}
		else
		{
			GM->RequestQuit();
		}
		return true;
	}
	return false;
}

void UMurimPlaytestHookSubsystem::HandleForceWeatherStep(const FMurimPlaytestStep& Step, UMurimTimeWeatherSubsystem* TW)
{
	SeedDeterministicCaptureRng();
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (!Step.bFlag && Extra.bHasLockedForcedWeather && Step.Speed == 0)
	{
		// Preserve previously locked Rain/Snow/Mist instead of reverting to Clear on legacy speed=0/flag=false steps.
		TW->ForceWeather(Extra.LockedForcedWeather, true);
	}
	else
	{
		Extra.LockedForcedWeather = IntToWeather(Step.Speed);
		Extra.bHasLockedForcedWeather = true;
		Extra.bPrecipitationSettledForPose = false;
		TW->ForceWeather(Extra.LockedForcedWeather, Step.bFlag);
	}
	FramesSinceVisualOverride = 0;
}

bool UMurimPlaytestHookSubsystem::DispatchClockStep(const FMurimPlaytestStep& Step, UMurimTimeWeatherSubsystem* TW)
{
	if (!TW)
	{
		return false;
	}
	if (Step.Op == TEXT("force_clock"))
	{
		SeedDeterministicCaptureRng();
		TW->ForceClockState(Step.Year, IntToSeason(Step.Season), Step.Day, Step.TickInDay);
		TW->SetPaused(Step.bFlag);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("force_weather"))
	{
		HandleForceWeatherStep(Step, TW);
		return true;
	}
	if (Step.Op == TEXT("advance_ticks"))
	{
		TW->AdvanceTimeTicks(static_cast<uint64>(FMath::Max(0, Step.Ticks)));
		const FPlaytestExtraState& Extra = GetExtraState(this);
		if (Extra.bHasLockedForcedWeather && TW->GetDisplayWeather() != Extra.LockedForcedWeather)
		{
			TW->ForceWeather(Extra.LockedForcedWeather, true);
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("pass_time"))
	{
		SeedDeterministicCaptureRng();
		FPlaytestExtraState& Extra = GetExtraState(this);
		Extra.bHasLockedForcedWeather = false;
		Extra.bPrecipitationSettledForPose = false;
		const EMurimPassTimePreset Preset = static_cast<EMurimPassTimePreset>(
		    FMath::Clamp(Step.Speed, 0, static_cast<int32>(EMurimPassTimePreset::NextSeason)));
		TW->ExecutePassTime(Preset, FMath::Clamp(Step.CustomHours, 1, 24));
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("toggle_pause"))
	{
		TW->TogglePause();
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchCameraStep(const FMurimPlaytestStep& Step, AMurimGhostCamera* GhostCamera)
{
	if (!GhostCamera)
	{
		return false;
	}
	if (Step.Op == TEXT("set_camera_pose"))
	{
		AMurimGameMode::EnsureDetailSublevelLoaded(GetWorld());
		GetExtraState(this).bPrecipitationSettledForPose = false;
		GhostCamera->SetCameraPoseForPlaytest(Step.X, Step.Y, Step.Z, Step.YawDeg, Step.PitchDeg);
		AMurimPlayerController* PC = ResolvePlayerController();
		if (PC)
		{
			if (APlayerCameraManager* CamMgr = PC->PlayerCameraManager)
			{
				CamMgr->UpdateCamera(0.0f);
				CamMgr->SetGameCameraCutThisFrame();
			}
		}
		FlushLandscapeGrassAtCamera(GetWorld(), PC, GhostCamera, true);
		RemainingWaitFrames = FMath::Max(RemainingWaitFrames, 12);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("home_reset"))
	{
		GhostCamera->RequestHomeTransition();
		FramesSinceVisualOverride = 0;
		return true;
	}
	return false;
}

namespace
{
void ApplyWindowResolutionResize(int32 TargetW, int32 TargetH)
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->ApplyDisplaySettings(EMurimWindowModeOption::Windowed, TargetW, TargetH, Settings->IsVSyncEnabled());
	}
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	if (TSharedPtr<SWindow> Win = GEngine->GameViewport->GetWindow())
	{
		const float Dpi = FMath::Max(0.5f, Win->GetDPIScaleFactor());
		Win->Resize(FVector2D(static_cast<float>(TargetW) / Dpi, static_cast<float>(TargetH) / Dpi));
	}
	if (FSceneViewport* SceneVp = GEngine->GameViewport->GetGameViewport())
	{
		SceneVp->SetFixedViewportSize(static_cast<uint32>(TargetW), static_cast<uint32>(TargetH));
	}
}

void ScrollControlsBoxToEnd(UWorld* World)
{
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	UMurimSettingsModalWidget* Modal = UI ? UI->GetSettingsModalWidget() : nullptr;
	UScrollBox* ScrollBox = (Modal && Modal->WidgetTree)
	                            ? Cast<UScrollBox>(Modal->WidgetTree->FindWidget(TEXT("ControlsScrollBox")))
	                            : nullptr;
	if (ScrollBox)
	{
		ScrollBox->ScrollToEnd();
		ScrollBox->InvalidateLayoutAndVolatility();
	}
}
} // namespace

bool UMurimPlaytestHookSubsystem::DispatchGlobalSettingsInputStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("ui_set_graphics_preset"))
	{
		ApplyGraphicsPresetStep(Step);
		if (!Step.Target.IsEmpty())
		{
			GetExtraState(this).LastRequestedGraphicsPreset = Step.Target;
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("set_camera_settings"))
	{
		ApplyCameraSettingsStep(Step);
		return true;
	}
	if (Step.Op == TEXT("set_resolution"))
	{
		ExpectedCaptureWidth = FMath::Max(1280, Step.Width);
		ExpectedCaptureHeight = FMath::Max(720, Step.Height);
		ResolutionSettleWaitFrames = 0;
		ConsecutiveSettledFrames = 0;
		bOffscreenSceneFallbackForCapture = false;
		LastObservedViewportSize = FIntPoint::ZeroValue;
		LastObservedBackbufferSize = FIntPoint::ZeroValue;
		ApplyWindowResolutionResize(ExpectedCaptureWidth, ExpectedCaptureHeight);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("ui_scroll_controls_end") || Step.Op == TEXT("scroll_controls_end"))
	{
		ScrollControlsBoxToEnd(GetWorld());
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("set_cursor_hidden"))
	{
		bScriptCursorHidden = Step.bFlag;
		ApplyCaptureCursorHidden(Step.bFlag);
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchControllerInputStep(const FMurimPlaytestStep& Step,
                                                              AMurimPlayerController* PC)
{
	if (!PC)
	{
		return false;
	}
	if (Step.Op == TEXT("inject_key"))
	{
		if (PC->GetControlledHero() && PC->IsWalkToggled() != Step.bAlt)
		{
			PC->InjectHeroWalkToggle(); // On foot Alt switches between jog and walk, so "alt" asks for the walk
		}
		PC->InjectSyntheticKeyAxis(Step.Forward, Step.Right, Step.Up, Step.bFlag, Step.bAlt);
		GetExtraState(this).HeroWatchdog.SetMoveInputHeld(Step.Forward != 0 || Step.Right != 0);
		return true;
	}
	if (Step.Op == TEXT("inject_look"))
	{
		PC->InjectSyntheticMouseLook(FVector2D(Step.X, Step.Y));
		return true;
	}
	if (Step.Op == TEXT("inject_wheel"))
	{
		PC->InjectSyntheticWheelSteps(Step.WheelNotches);
		return true;
	}
	if (Step.Op == TEXT("hero_jump"))
	{
		PC->InjectHeroJump();
		return true;
	}
	if (Step.Op == TEXT("hero_shoulder_swap"))
	{
		PC->InjectHeroShoulderSwap();
		return true;
	}
	if (Step.Op == TEXT("interact_door"))
	{
		PC->TriggerInteractDoor();
		return true;
	}
	if (Step.Op == TEXT("return_home"))
	{
		PC->TriggerReturnHome();
		GetExtraState(this).HeroWatchdog.NotifyTeleport();
		return true;
	}
	if (Step.Op == TEXT("simulate_focus"))
	{
		PC->SimulateApplicationFocusChanged(Step.bFlag);
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchInputStep(const FMurimPlaytestStep& Step, AMurimPlayerController* PC)
{
	return DispatchGlobalSettingsInputStep(Step) || DispatchControllerInputStep(Step, PC);
}

namespace
{
bool TryEvaluateScalarRangeAssert(const FMurimPlaytestStep& Step, const AMurimGhostCamera* GhostCamera,
                                  const UMurimTimeWeatherSubsystem* TW, bool& OutPass, FString& OutDetail)
{
	if (Step.Target == TEXT("bounds_x") && GhostCamera)
	{
		const double Value = GhostCamera->GetPose().PositionCm.X;
		OutPass = (Value >= Step.MinDelta && Value <= Step.MaxDelta);
		OutDetail = FString::Printf(TEXT("%s=%.4f"), *Step.Target, Value);
		return true;
	}
	if (Step.Target == TEXT("bounds_y") && GhostCamera)
	{
		const double Value = GhostCamera->GetPose().PositionCm.Y;
		OutPass = (Value >= Step.MinDelta && Value <= Step.MaxDelta);
		OutDetail = FString::Printf(TEXT("%s=%.4f"), *Step.Target, Value);
		return true;
	}
	if ((Step.Target == TEXT("bounds_z") || Step.Target == TEXT("pos_z")) && GhostCamera)
	{
		const double Value = GhostCamera->GetPose().PositionCm.Z;
		OutPass = (Value >= Step.MinDelta && Value <= Step.MaxDelta);
		OutDetail = FString::Printf(TEXT("%s=%.4f"), *Step.Target, Value);
		return true;
	}
	if (!TW)
	{
		return false;
	}
	const FMurimWorldEnvironmentSnapshot& Env = TW->GetEnvironmentSnapshot();
	struct FScalarTarget
	{
		const TCHAR* Name;
		double Value;
	};
	const FScalarTarget Targets[] = {
	    {TEXT("puddle_fill"), Env.PuddleFill},
	    {TEXT("rain_intensity"), Env.RainIntensity},
	    {TEXT("snow_cover"), Env.SnowCover},
	    {TEXT("frost_level"), Env.FrostLevel},
	    {TEXT("morning_mist_weight"), Env.MorningMistWeight},
	    {TEXT("sunbeam_intensity"), Env.SunbeamIntensity},
	    {TEXT("urban_light_weight"), Env.UrbanLightWeight},
	};
	for (const FScalarTarget& Entry : Targets)
	{
		if (Step.Target == Entry.Name)
		{
			OutPass = (Entry.Value >= Step.MinDelta && Entry.Value <= Step.MaxDelta);
			OutDetail = FString::Printf(TEXT("%s=%.4f"), *Step.Target, Entry.Value);
			return true;
		}
	}
	return false;
}

struct FPlaytestRuntimeAssertContext
{
	AMurimGameMode* GM = nullptr;
	AMurimGhostCamera* GhostCamera = nullptr;
	UMurimTimeWeatherSubsystem* TW = nullptr;
	UWorld* World = nullptr;
};

bool MatchesDoorState(const FMurimDoorStateModel& Model, bool bOpen, bool bRequireTravel)
{
	if ((Model.GetTargetState() == EMurimDoorTargetState::Open) != bOpen)
	{
		return false;
	}
	return !bRequireTravel || (!Model.IsMoving() && FMath::IsNearlyEqual(Model.GetOpenAmount01(), bOpen ? 1.0 : 0.0));
}

bool TryEvaluateDoorAndLightAssert(const FMurimPlaytestStep& Step, const FPlaytestRuntimeAssertContext& Ctx,
                                   bool& OutPass, FString& OutDetail)
{
	const bool bRequireTravel = Step.Target == TEXT("door_fully_open");
	if (Step.Target == TEXT("door_open") || bRequireTravel)
	{
		UMurimDoorRegistrySubsystem* Registry =
		    Ctx.World ? Ctx.World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
		AMurimDoorActor* Door = Registry ? Registry->FindDoorById(Step.OutputName) : nullptr;
		if (!Door && !bRequireTravel && Ctx.GhostCamera)
		{
			Door = Ctx.GhostCamera->GetTargetDoorActor();
		}
		OutPass = Door && MatchesDoorState(Door->GetDoorModel(), Step.bFlag, bRequireTravel);
		OutDetail = Door ? Door->GetDoorId() : TEXT("missing door");
		return true;
	}
	if (Step.Target == TEXT("shadow_urban_lights"))
	{
		const int32 Count = Ctx.TW ? Ctx.TW->GetShadowCastingUrbanLightCount() : -1;
		OutPass = (Ctx.TW != nullptr) && (Count >= 0 && Count <= MurimConfigLimits::MaxShadowCastingUrbanLights);
		OutDetail = FString::Printf(TEXT("shadowUrbanLights=%d"), Count);
		return true;
	}
	return false;
}

bool EvaluateWithinBoundsAssert(const FMurimPlaytestStep& Step, const AMurimGhostCamera* GhostCamera, bool& OutPass,
                                FString& OutDetail)
{
	if (!GhostCamera)
	{
		OutPass = false;
		OutDetail = TEXT("missing GhostCamera");
		return true;
	}
	const FMurimVec3& Pos = GhostCamera->GetPose().PositionCm;
	const FMurimShuangjinBoundsConfig& Bounds = GhostCamera->GetBoundsConfig();
	const bool bFinite = FMath::IsFinite(Pos.X) && FMath::IsFinite(Pos.Y) && FMath::IsFinite(Pos.Z);
	const bool bInX = (Pos.X >= Bounds.PlayableMinXCm) && (Pos.X <= Bounds.PlayableMaxXCm);
	const bool bInY = (Pos.Y >= Bounds.PlayableMinYCm) && (Pos.Y <= Bounds.PlayableMaxYCm);
	const bool bInZ = (Pos.Z >= Bounds.MinWaterClearanceCm) && (Pos.Z <= Bounds.SkyCeilingZCm);
	const bool bWithin = bFinite && bInX && bInY && bInZ;
	OutPass = (bWithin == Step.bFlag);
	OutDetail = FString::Printf(TEXT("within_bounds=%d pos=(%.2f,%.2f,%.2f)"), bWithin ? 1 : 0, Pos.X, Pos.Y, Pos.Z);
	return true;
}

bool TryEvaluateRuntimeFlagAssert(const FMurimPlaytestStep& Step, const FPlaytestRuntimeAssertContext& Ctx,
                                  bool& OutPass, FString& OutDetail)
{
	OutDetail = TEXT("ok");
	if (Step.Target == TEXT("paused"))
	{
		OutPass = (Ctx.TW != nullptr) && (Ctx.TW->IsPaused() == Step.bFlag);
		return true;
	}
	if (Step.Target == TEXT("hud_hidden"))
	{
		OutPass = (Ctx.GM != nullptr) && (Ctx.GM->IsHudHidden() == Step.bFlag);
		return true;
	}
	if (Step.Target == TEXT("sheltered"))
	{
		OutPass = (Ctx.TW != nullptr) && (Ctx.TW->IsCameraSheltered() == Step.bFlag);
		OutDetail = FString::Printf(TEXT("sheltered=%d"), Ctx.TW && Ctx.TW->IsCameraSheltered() ? 1 : 0);
		return true;
	}
	if (Step.Target == TEXT("district"))
	{
		OutPass = (Ctx.TW != nullptr) && (Ctx.TW->GetCurrentDistrictDisplayName() == Step.OutputName ||
		                                  static_cast<int32>(Ctx.TW->GetCurrentDistrict()) == Step.Speed);
		OutDetail = Ctx.TW ? Ctx.TW->GetCurrentDistrictDisplayName() : TEXT("missing TimeWeatherSubsystem");
		return true;
	}
	if (Step.Target == TEXT("within_bounds"))
	{
		return EvaluateWithinBoundsAssert(Step, Ctx.GhostCamera, OutPass, OutDetail);
	}
	return TryEvaluateDoorAndLightAssert(Step, Ctx, OutPass, OutDetail);
}
} // namespace

bool UMurimPlaytestHookSubsystem::HandleAssertSessionStateStep(const FMurimPlaytestStep& Step,
                                                               const AMurimGameMode* GM)
{
	EMurimGameSessionState Expected = EMurimGameSessionState::TitleScreen;
	const bool bParsed = MurimPlaytestTelemetry::TryParseSessionStateName(Step.Target, Expected);
	const bool bPass = (GM != nullptr) && bParsed && (GM->GetSessionState() == Expected);
	const FString ActualStr =
	    GM ? FString(MurimPlaytestTelemetry::SessionStateToString(GM->GetSessionState())) : TEXT("missing GameMode");
	const FString Detail = FString::Printf(TEXT("expected=%s actual=%s"), *Step.Target, *ActualStr);
	RecordAssertionResult(TEXT("assert_session_state"), bPass, Detail);
	return true;
}

namespace
{
int32 ResolveHeroMaxRescues(const FMurimPlaytestStep& Step)
{
	if (Step.bHasMaxRescues)
	{
		return FMath::Max(0, Step.MaxRescues);
	}
	if (Step.bHasSpeed && Step.Speed >= 0)
	{
		return Step.Speed;
	}
	return 0;
}

bool EvaluateActiveHeroChecks(const AMurimHeroCharacter& Hero, const FMurimPlaytestStep& Step,
                              const FPlaytestExtraState& Extra, FString& OutDetail)
{
	const bool bHasBody = Hero.GetMesh() != nullptr && Hero.GetMesh()->GetSkeletalMeshAsset() != nullptr;
	const bool bGrounded = Hero.GetMotion().bGrounded;
	const int32 Rescues = Hero.GetRescueCount();
	const int32 MaxRescues = ResolveHeroMaxRescues(Step);
	const FVector Feet = Hero.GetFeetCm();
	const double TravelCm =
	    Extra.bHasHeroCheckpoint ? FVector::Dist2D(Feet, Extra.HeroCheckpointCm) : Extra.HeroWatchdog.TotalTravelCm;
	const double ReqTravelCm = (Step.bHasMinValue && Step.MinDelta > 0.0) ? Step.MinDelta : 0.0;
	const bool bGroundOk = !Step.bRequireGrounded || bGrounded;
	const bool bTravelOk = TravelCm >= ReqTravelCm;
	const bool bPass =
	    bHasBody && bGroundOk && (Rescues <= MaxRescues) && (Extra.HeroWatchdog.StuckEventCount == 0) && bTravelOk;
	OutDetail = FString::Printf(TEXT("active=1 hasBody=%d grounded=%d rescues=%d/%d stuck=%d travelCm=%.1f/%.1f"),
	                            static_cast<int32>(bHasBody), static_cast<int32>(bGrounded), Rescues, MaxRescues,
	                            Extra.HeroWatchdog.StuckEventCount, TravelCm, ReqTravelCm);
	return bPass;
}
} // namespace

bool UMurimPlaytestHookSubsystem::HandleAssertHeroStep(const FMurimPlaytestStep& Step, const AMurimGameMode* GM)
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	const AMurimHeroCharacter* Hero = (GM && GM->IsHeroActive()) ? GM->GetHero() : nullptr;
	if (!Hero)
	{
		RecordAssertionResult(TEXT("assert_hero"), false, TEXT("active=0 hero inactive or missing"));
		return true;
	}
	FString Detail;
	const bool bPass = EvaluateActiveHeroChecks(*Hero, Step, Extra, Detail);
	if (Step.OutputName.Equals(TEXT("checkpoint"), ESearchCase::IgnoreCase))
	{
		Extra.HeroCheckpointCm = Hero->GetFeetCm();
		Extra.bHasHeroCheckpoint = true;
	}
	RecordAssertionResult(TEXT("assert_hero"), bPass, Detail);
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleAuditMaterialsStep(const FMurimPlaytestStep& Step)
{
	UWorld* World = GetWorld();
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (!World)
	{
		Extra.LastMissingMaterialCount = -1;
		Extra.LastMissingMaterials.Reset();
		if (Step.bFlag)
		{
			RecordAssertionResult(TEXT("audit_materials"), false, TEXT("missing world"));
		}
		return true;
	}
	const FMurimMaterialAuditResult Result = MurimPlaytestTelemetry::AuditWorldMaterials(*World);
	Extra.LastMissingMaterialCount = Result.MissingCount;
	Extra.LastMissingMaterials = Result.MissingEntries;
	if (Step.bFlag)
	{
		const FString Detail = FString::Printf(TEXT("missing=%d components=%d slots=%d"), Result.MissingCount,
		                                       Result.AuditedComponentCount, Result.AuditedSlotCount);
		RecordAssertionResult(TEXT("audit_materials"), Result.MissingCount == 0, Detail);
	}
	if (!Step.OutputName.IsEmpty())
	{
		const FString AuditJson = MurimPlaytestTelemetry::BuildMaterialAuditJson(
		    PlaytestRunId, ScriptCheckId.IsEmpty() ? TEXT("PT") : ScriptCheckId, Result);
		WriteSanitizedJsonArtifact(Step.OutputName, AuditJson);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::DispatchAssertStep(const FMurimPlaytestStep& Step, AMurimGameMode* GM,
                                                     AMurimGhostCamera* GhostCamera, UMurimTimeWeatherSubsystem* TW)
{
	if (Step.Op == TEXT("assert_vfx_states"))
	{
		return DispatchVfxAssertStep(Step, TW);
	}
	if (Step.Op == TEXT("assert_graphics_state"))
	{
		FString Detail;
		const bool bPass = EvaluateGraphicsStateAssert(Step, Detail);
		RecordAssertionResult(TEXT("assert_graphics_state"), bPass, Detail);
		return true;
	}
	if (Step.Op == TEXT("assert_session_state"))
	{
		return HandleAssertSessionStateStep(Step, GM);
	}
	if (Step.Op == TEXT("assert_hero"))
	{
		return HandleAssertHeroStep(Step, GM);
	}
	if (Step.Op == TEXT("audit_materials"))
	{
		return HandleAuditMaterialsStep(Step);
	}
	if (Step.Op != TEXT("assert_state"))
	{
		return false;
	}

	bool bPass = false;
	FString Detail = TEXT("ok");
	const FPlaytestRuntimeAssertContext Ctx{GM, GhostCamera, TW, GetWorld()};
	if (!TryEvaluateRuntimeFlagAssert(Step, Ctx, bPass, Detail) &&
	    !TryEvaluateScalarRangeAssert(Step, GhostCamera, TW, bPass, Detail))
	{
		bPass = false;
		Detail = FString::Printf(TEXT("unknown assert_state target '%s' or missing subsystem"), *Step.Target);
	}

	RecordAssertionResult(Step.Target, bPass, Detail);
	return true;
}

bool UMurimPlaytestHookSubsystem::DispatchVfxAssertStep(const FMurimPlaytestStep& Step,
                                                        const UMurimTimeWeatherSubsystem* TW)
{
	if (!TW)
	{
		RecordAssertionResult(Step.Target.IsEmpty() ? TEXT("assert_vfx_states") : Step.Target, false,
		                      TEXT("missing TimeWeatherSubsystem"));
		return true;
	}

	struct FVfxCheckSpec
	{
		FName SceneTag;
		const TCHAR* Label;
		double Expected;
	};
	const FVfxCheckSpec Checks[] = {
	    {MurimSceneTags::BlossomPetalsVfx, TEXT("blossomPetal"), Step.ExpectedBlossomPetal},
	    {MurimSceneTags::SunlitMotesVfx, TEXT("sunlitMote"), Step.ExpectedSunlitMote},
	    {MurimSceneTags::FirefliesVfx, TEXT("firefly"), Step.ExpectedFirefly},
	    {MurimSceneTags::WindGustVfx, TEXT("windGust"), Step.ExpectedWindGust},
	    {MurimSceneTags::ValleyMistVfx, TEXT("valleyMist"), Step.ExpectedValleyMist},
	    {MurimSceneTags::RainVfx, TEXT("rain"), Step.ExpectedRain},
	    {MurimSceneTags::SnowVfx, TEXT("snow"), Step.ExpectedSnow},
	    {MurimSceneTags::AutumnLeavesVfx, TEXT("autumnLeaves"), Step.ExpectedAutumnLeaves},
	};

	const float Tol = FMath::Max(1e-4f, static_cast<float>(Step.Tolerance));
	const FNiagaraVariable SpawnVar(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SpawnRateScale);
	bool bAllPassed = true;
	FString Detail;
	for (const FVfxCheckSpec& Entry : Checks)
	{
		if (Entry.Expected < -0.5 && Entry.Expected > -1.5)
		{
			continue;
		}
		const UNiagaraComponent* Comp = TW->GetBoundVfxComponent(Entry.SceneTag);
		const float Actual =
		    Comp ? Comp->GetOverrideParameters().GetParameterValueOrDefault<float>(SpawnVar, -1.0f) : -1.0f;
		const bool bEntryOk =
		    (Entry.Expected <= -1.5)
		        ? (Comp != nullptr && Actual > 0.05f)
		        : (Comp != nullptr && Actual >= 0.0f && FMath::Abs(Actual - static_cast<float>(Entry.Expected)) <= Tol);
		if (!bEntryOk)
		{
			bAllPassed = false;
			Detail += Comp ? FString::Printf(TEXT(" %s=%.3f(exp=%.3f)"), Entry.Label, Actual, Entry.Expected)
			               : FString::Printf(TEXT(" %s=missing"), Entry.Label);
		}
	}

	RecordAssertionResult(Step.Target.IsEmpty() ? TEXT("assert_vfx_states") : Step.Target, bAllPassed,
	                      bAllPassed ? TEXT("ok") : Detail.TrimStart());
	return true;
}

namespace
{
FString FormatPt15PerfCsv(const UMurimPlaytestHookSubsystem::FMurimPerfSummary& Perf)
{
	return FString::Printf(
	    TEXT("frames,validFrameSamples,validGpuSamples,viewportW,viewportH,backbufferW,backbufferH,"
		     "screenPercentageActual,activeUpscalerRenderer,meanFrameMs,p95FrameMs,peakFrameMs,"
		     "meanGameThreadMs,meanRenderThreadMs,meanGpuMs,peakDrawCalls,assetVramMiB,peakTextureVramMiB,"
		     "peakRenderTargetMiB,naniteStreamingPoolMiB,rvtPoolAllocatedMiB,staticMeshGeometryMiB,"
		     "residencyOverlapExcludedMiB,totalReportedAssetResidencyMiB\n"
		     "%d,%d,%d,%d,%d,%d,%d,%.2f,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n"),
	    Perf.FrameCount, Perf.ValidFrameSampleCount, Perf.ValidGpuSampleCount, Perf.ViewportWidth, Perf.ViewportHeight,
	    Perf.BackbufferWidth, Perf.BackbufferHeight, Perf.ScreenPercentageActual, *Perf.ActiveUpscalerRenderer,
	    Perf.MeanFrameMs, Perf.P95FrameMs, Perf.PeakFrameMs, Perf.MeanGameThreadMs, Perf.MeanRenderThreadMs,
	    Perf.MeanGpuMs, Perf.PeakDrawCalls, Perf.AssetVramMiB, Perf.PeakTextureVramMiB, Perf.PeakRenderTargetMiB,
	    Perf.NaniteStreamingPoolMiB, Perf.RvtPoolAllocatedMiB, Perf.StaticMeshGeometryMiB,
	    Perf.ResidencyOverlapExcludedMiB, Perf.TotalReportedAssetResidencyMiB);
}
bool RenderUserWidgetToBitmap(UWorld* World, UTextureRenderTarget2D* RT, UUserWidget* Widget, int32 TargetW,
                              int32 TargetH, const FLinearColor& ClearCol, TArray<FColor>& OutBitmap)
{
	if (!World || !RT || !Widget || TargetW <= 0 || TargetH <= 0)
	{
		return false;
	}
	UKismetRenderingLibrary::ClearRenderTarget2D(World, RT, ClearCol);

	TSharedRef<SWidget> SlateRoot = Widget->TakeWidget();
	SlateRoot->SlatePrepass(1.0f);
	FWidgetRenderer Renderer(true, false);
	Renderer.DrawWidget(RT, SlateRoot, 1.0f, FVector2D(TargetW, TargetH), 0.0f);
	FlushRenderingCommands();

	FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
	return Res && Res->ReadPixels(OutBitmap) && OutBitmap.Num() == TargetW * TargetH;
}

void BlendUiLayerOntoScene(TArray<FColor>& ScenePixels, const TArray<FColor>& UiPixels)
{
	const int32 Count = FMath::Min(ScenePixels.Num(), UiPixels.Num());
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FColor& Ui = UiPixels[Idx];
		if (Ui.A == 0)
		{
			continue;
		}
		if (Ui.A == 255)
		{
			ScenePixels[Idx] = Ui;
			continue;
		}
		// FWidgetRenderer onto a transparent (0,0,0,0) RT produces premultiplied RGB; use SrcOver directly
		// instead of multiplying Ui.RGB by Alpha a second time (which darkened translucent modal backdrops).
		FColor& Dst = ScenePixels[Idx];
		const float InvAlpha = 1.0f - (static_cast<float>(Ui.A) / 255.0f);
		Dst.R =
		    static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(static_cast<float>(Ui.R) + Dst.R * InvAlpha), 0, 255));
		Dst.G =
		    static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(static_cast<float>(Ui.G) + Dst.G * InvAlpha), 0, 255));
		Dst.B =
		    static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(static_cast<float>(Ui.B) + Dst.B * InvAlpha), 0, 255));
		Dst.A = 255;
	}
}

void CompositeModalCursorOffscreen(UWorld* World, UTextureRenderTarget2D* CursorRT, const AMurimGameMode* GM,
                                   const FPlaytestExtraState& Extra, const FIntPoint& TargetSize,
                                   TArray<FColor>& InOutBitmap)
{
	const int32 TargetW = TargetSize.X;
	const int32 TargetH = TargetSize.Y;
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	if (!UI || !CursorRT || !GM || GM->GetSessionState() == EMurimGameSessionState::LiveCity)
	{
		return;
	}
	if ((Extra.bExplicitCursorOverride || Extra.bInControlStatePreview) && !UI->IsCursorPreviewVisible())
	{
		return;
	}
	UMurimCursorWidget* TempCursor = CreateWidget<UMurimCursorWidget>(World);
	if (!TempCursor)
	{
		return;
	}
	TempCursor->SetStyleHelper(UI->GetStyleHelper());
	TempCursor->EnsureWidgetTreeBuilt();
	TempCursor->SetCursorState(EMurimCursorVisualState::Default);

	const FVector2D CursorPos =
	    (Extra.bExplicitCursorOverride && Extra.bHasExplicitCursorPos)
	        ? Extra.ExplicitCursorPosPx
	        : ComputeModalCursorPreviewPosition(World, GM->GetSessionState(), TargetW, TargetH, true);
	UKismetRenderingLibrary::ClearRenderTarget2D(World, CursorRT, FLinearColor(0.0f, 0.0f, 0.0f, 0.0f));

	TSharedRef<SWidget> CursorOverlay =
	    SNew(SOverlay) + SOverlay::Slot()
	                         .HAlign(HAlign_Left)
	                         .VAlign(VAlign_Top)
	                         .Padding(FMargin(static_cast<float>(CursorPos.X), static_cast<float>(CursorPos.Y), 0.0f,
							                  0.0f))[TempCursor->TakeWidget()];
	CursorOverlay->SlatePrepass(1.0f);
	FWidgetRenderer Renderer(true, false);
	Renderer.DrawWidget(CursorRT, CursorOverlay, 1.0f, FVector2D(TargetW, TargetH), 0.0f);
	FlushRenderingCommands();

	TArray<FColor> CursorBitmap;
	if (FTextureRenderTargetResource* Res = CursorRT->GameThread_GetRenderTargetResource();
	    Res && Res->ReadPixels(CursorBitmap) && CursorBitmap.Num() == TargetW * TargetH)
	{
		BlendUiLayerOntoScene(InOutBitmap, CursorBitmap);
	}
}
} // namespace

void UMurimPlaytestHookSubsystem::TryCaptureCompanionPassTimeState(const FString& OutPath)
{
	const FString CleanName = FPaths::GetCleanFilename(OutPath);
	if (!CleanName.StartsWith(TEXT("_PT-13-st-cam-")) || !CleanName.EndsWith(TEXT(".png")))
	{
		return;
	}
	UWorld* World = GetWorld();
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	UMurimPassTimeModalWidget* PassTime = UI ? UI->GetPassTimeModalWidget() : nullptr;
	if (!PassTime)
	{
		return;
	}
	const FString StateSuffix = CleanName.Mid(14, CleanName.Len() - 18); // idle/hover/pressed/selected/disabled
	EMurimControlState PreviewState = EMurimControlState::Idle;
	TryParseControlStateSuffix(StateSuffix, PreviewState);

	const ESlateVisibility PrevVis = PassTime->GetVisibility();
	PassTime->SetVisibility(ESlateVisibility::Visible);
	PassTime->RefreshFromTimeWeather();
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::PassTimePreset, PreviewState);
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::ActionButton, PreviewState);

	const FString PassPath =
	    FPaths::Combine(FPaths::GetPath(OutPath), FString::Printf(TEXT("_PT-13-st-pass-%s.png"), *StateSuffix));
	UTextureRenderTarget2D* UiRT = EnsureCachedOffscreenUiRT(ExpectedCaptureWidth, ExpectedCaptureHeight);
	TArray<FColor> PassBitmap;
	const bool bRendered = RenderUserWidgetToBitmap(World, UiRT, PassTime, ExpectedCaptureWidth, ExpectedCaptureHeight,
	                                                FLinearColor(0.06f, 0.055f, 0.05f, 1.0f), PassBitmap);
	PassTime->SetVisibility(PrevVis);
	if (!bRendered)
	{
		return;
	}
	for (FColor& Px : PassBitmap)
	{
		Px.A = 255;
	}
	TArray64<uint8> PngBytes;
	FImageUtils::PNGCompressImageArray(ExpectedCaptureWidth, ExpectedCaptureHeight, PassBitmap, PngBytes);
	if (PngBytes.Num() > 0 && FFileHelper::SaveArrayToFile(PngBytes, *PassPath))
	{
		WriteCaptureMetaSidecar(PassPath, ExpectedCaptureWidth, ExpectedCaptureHeight, true);
	}
}

bool UMurimPlaytestHookSubsystem::TriggerCaptureToPath(const FString& OutPath, const FString& FailureTag)
{
	FlushLandscapeGrassAtCamera(GetWorld(), ResolvePlayerController(), ResolveGhostCamera(), false);
	TryCaptureCompanionPassTimeState(OutPath);

	if (!bOffscreenSceneFallbackForCapture)
	{
		return RequestPlaytestScreenshot(OutPath);
	}
	if (!CaptureSceneAndUiOffscreenToPng(OutPath, ExpectedCaptureWidth, ExpectedCaptureHeight))
	{
		RecordAssertionResult(FailureTag, false, TEXT("offscreen fallback capture failed"));
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleCaptureMotionPair(const FMurimPlaytestStep& Step, const FString& OutDir,
                                                          const FString& SafeName)
{
	FString BaseName = SafeName;
	if (BaseName.EndsWith(TEXT(".png"), ESearchCase::IgnoreCase))
	{
		BaseName.LeftChopInline(4);
	}
	const FString PathT0 = FPaths::Combine(OutDir, BaseName + TEXT("-t0.png"));
	PendingMotionPairSecondPath = FPaths::Combine(OutDir, BaseName + TEXT("-t1.png"));
	PendingMotionPairDurationSec = (Step.DurationSec > 0.0) ? Step.DurationSec : 1.2;
	bMotionPairPendingWait = true;
	bMotionPairPendingSecondCapture = false;
	return TriggerCaptureToPath(PathT0, BaseName + TEXT("-t0.png"));
}

void UMurimPlaytestHookSubsystem::HandleSampleTelemetry(const FMurimPlaytestStep& Step)
{
	if (bActivePerfWindow)
	{
		EndPerfWindow();
	}
	if (IsInGameThread() && GIsThreadedRendering && FindRtTracker(this).IsValid())
	{
		FlushRenderingCommands();
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	SampleMemoryNowIntoAccum(Extra.PerfWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	WriteSanitizedJsonArtifact(Step.OutputName, BuildSanitizedTelemetryJson(Step.Target));
	if (Step.Target == TEXT("PT-15"))
	{
		WriteSanitizedJsonArtifact(TEXT("PT-15-perf.csv"), FormatPt15PerfCsv(BuildPerfSummary()));
	}
	ResetWallPerfAnchors();
}

void UMurimPlaytestHookSubsystem::HandleResetSoakBaselineStep()
{
	PerfAccum = FMurimPerfAccum{};
	ResetRtCpuSampling(this);
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (!Extra.PerfWallAccum)
	{
		Extra.PerfWallAccum = MakeUnique<FMurimWallPerfAccum>();
	}
	Extra.PerfWallAccum->Reset();
	SampleMemoryNowIntoAccum(Extra.PerfWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	if (bActivePerfWindow)
	{
		ActiveWindowAccum = FMurimPerfAccum{};
		ActiveWindowStartRtFrames = 0;
		ActiveWindowStartRtSec = 0.0;
		if (!Extra.ActiveWindowWallAccum)
		{
			Extra.ActiveWindowWallAccum = MakeUnique<FMurimWallPerfAccum>();
		}
		Extra.ActiveWindowWallAccum->Reset();
		SampleMemoryNowIntoAccum(Extra.ActiveWindowWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	}
	ResetWallPerfAnchors();
}

bool UMurimPlaytestHookSubsystem::DispatchPerfControlStep(const FMurimPlaytestStep& Step)
{
	if ((Step.Op == TEXT("perf_window_begin") || Step.Op == TEXT("begin_perf_window")) && !Step.Target.IsEmpty())
	{
		BeginPerfWindow(Step.Target);
		return true;
	}
	if (Step.Op == TEXT("perf_window_end") || Step.Op == TEXT("end_perf_window"))
	{
		EndPerfWindow();
		return true;
	}
	if (Step.Op == TEXT("reset_soak_baseline"))
	{
		HandleResetSoakBaselineStep();
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchArtifactStep(const FMurimPlaytestStep& Step)
{
	if (DispatchPerfControlStep(Step))
	{
		return true;
	}
	if (Step.OutputName.IsEmpty())
	{
		return false;
	}
	const FString SafeName = FPaths::GetCleanFilename(Step.OutputName);
	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), PlaytestOutDirRel);
	const FString OutPath = FPaths::Combine(OutDir, SafeName);

	if (Step.Op == TEXT("capture_ui_offscreen") || Step.Op == TEXT("ui_capture_offscreen"))
	{
		const int32 TargetW = Step.Width > 0 ? Step.Width : 3440;
		const int32 TargetH = Step.Height > 0 ? Step.Height : 1440;
		// Prefer live 3D scene + UI composite so ultrawide Settings captures show the live city behind the modal
		// (BF-02).
		const bool bOk = CaptureSceneAndUiOffscreenToPng(OutPath, TargetW, TargetH) ||
		                 CaptureUiWidgetOffscreenToPng(OutPath, TargetW, TargetH);
		if (!bOk)
		{
			RecordAssertionResult(SafeName, false, TEXT("capture_ui_offscreen failed"));
		}
		return true;
	}
	if (Step.Op == TEXT("capture_parity_board"))
	{
		FPlaytestExtraState& Extra = GetExtraState(this);
		Extra.ActiveParityBoard = !Step.ParityBoard.IsEmpty() ? Step.ParityBoard : Step.Target;
		Extra.ActiveParityBoardFile = Step.ParityBoardFile;
		const bool bStarted = TriggerCaptureToPath(OutPath, SafeName);
		if (bOffscreenSceneFallbackForCapture)
		{
			Extra.ActiveParityBoard.Reset();
			Extra.ActiveParityBoardFile.Reset();
		}
		return bStarted;
	}
	if (Step.Op == TEXT("capture_screenshot"))
	{
		return TriggerCaptureToPath(OutPath, SafeName);
	}
	if (Step.Op == TEXT("capture_motion_pair"))
	{
		return HandleCaptureMotionPair(Step, OutDir, SafeName);
	}
	if (Step.Op == TEXT("sample_telemetry"))
	{
		HandleSampleTelemetry(Step);
		return true;
	}
	return false;
}

namespace
{
bool IsPendingScreenshotStillRequested(const FMurimMotionPngQueue* Queue, const FString& PendingPath)
{
	if (!FScreenshotRequest::IsScreenshotRequested())
	{
		return false;
	}
	return !Queue || FScreenshotRequest::GetFilename().Equals(PendingPath, ESearchCase::CaseSensitive);
}

FString ResolveScreenshotTargetName(const FString& PendingPath)
{
	return PendingPath.IsEmpty() ? TEXT("capture_screenshot") : FPaths::GetCleanFilename(PendingPath);
}
} // namespace

bool UMurimPlaytestHookSubsystem::UpdateScreenshotWait()
{
	const bool bHasViewport =
	    (GEngine != nullptr && GEngine->GameViewport != nullptr && GEngine->GameViewport->Viewport != nullptr);
	return UpdateScreenshotWaitInternal(bHasViewport);
}

bool UMurimPlaytestHookSubsystem::UpdateScreenshotWaitInternal(bool bHasViewport)
{
	if (!bWaitingForScreenshot)
	{
		return false;
	}
	if (ScreenshotTimeoutFrames > 0)
	{
		--ScreenshotTimeoutFrames;
	}
	auto* Queue = GetExtraState(this).MotionPng.Get();
	const bool bStillRequested = IsPendingScreenshotStillRequested(Queue, PendingScreenshotPath);
	const bool bMotionRejected = Queue && Queue->HasRequest() && !bScreenshotCallbackCompleted;
	if (bMotionRejected)
	{
		// The native callback must have happened during the requesting frame's viewport draw.
		Queue->RejectViewport();
	}
	else if (bHasViewport && (bStillRequested || !bScreenshotCallbackCompleted) && ScreenshotTimeoutFrames > 0)
	{
		return true;
	}
	else if (bHasViewport && !bScreenshotCallbackCompleted && ScreenshotTimeoutFrames <= 0)
	{
		RecordAssertionResult(ResolveScreenshotTargetName(PendingScreenshotPath), false,
		                      TEXT("screenshot callback timed out"));
	}
	bWaitingForScreenshot = false;
	UnbindScreenshotDelegate();
	PendingScreenshotPath.Reset();
	if (bStillRequested)
	{
		FScreenshotRequest::Reset();
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::RequestPlaytestScreenshot(const FString& OutPath, bool bWaitAfterCapture,
                                                            bool bWriteSidecar)
{
	if (bScriptCursorHidden)
	{
		ApplyCaptureCursorHidden(true);
	}
	UnbindScreenshotDelegate();
	PendingScreenshotPath = OutPath;
	bPendingScreenshotWriteSidecar = bWriteSidecar;
	bScreenshotCallbackCompleted = false;
	bWaitingForScreenshot = true;
	ScreenshotTimeoutFrames = MaxScreenshotWaitFrames;
	if (bWaitAfterCapture)
	{
		RemainingWaitFrames = FMath::Max(RemainingWaitFrames, MinPostCaptureWaitFrames);
	}

	const FString OutDir = FPaths::GetPath(OutPath);
	if (!OutDir.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*OutDir, true);
	}

	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		ScreenshotCapturedHandle = UGameViewportClient::OnScreenshotCaptured().AddUObject(
		    this, &UMurimPlaytestHookSubsystem::HandleScreenshotCaptured);
	}

	// bShowUI=true ensures Title Screen, HUD, and world render together cleanly onto the swapchain.
	FScreenshotRequest::RequestScreenshot(OutPath, true, false);
	return true;
}

namespace
{
bool IsValidScreenshotBitmap(int32 Width, int32 Height, const TArray<FColor>& Bitmap)
{
	return Width > 0 && Height > 0 && Bitmap.Num() > 0 &&
	       static_cast<int64>(Bitmap.Num()) == static_cast<int64>(Width) * static_cast<int64>(Height);
}
} // namespace

void UMurimPlaytestHookSubsystem::HandleMotionScreenshot(int32 Width, int32 Height, const TArray<FColor>& Pixels,
                                                         bool bWriteSidecar)
{
	auto& Queue = *GetExtraState(this).MotionPng;
	if (!bContinuousRecordingActive || !bWriteSidecar || !IsValidScreenshotBitmap(Width, Height, Pixels) ||
	    Width != ExpectedCaptureWidth || Height != ExpectedCaptureHeight ||
	    !FScreenshotRequest::IsScreenshotRequested() ||
	    !Queue.MatchesRequest(ContinuousRecordFrameIndex - 1, GFrameCounter, PendingScreenshotPath,
	                          FScreenshotRequest::GetFilename()))
	{
		Queue.RejectViewport();
		return;
	}
	// Snapshot the clock, view and exposure before returning to the game loop.
	FString Json;
	if (!BuildCaptureMetaJson(PendingScreenshotPath, Width, Height, false, Json))
	{
		Json.Reset();
	}
	Queue.Submit(MoveTemp(Json), FIntPoint(Width, Height), Pixels);
}

void UMurimPlaytestHookSubsystem::HandleScreenshotCaptured(int32 InWidth, int32 InHeight,
                                                           const TArray<FColor>& InBitmap)
{
	UnbindScreenshotDelegate();
	bScreenshotCallbackCompleted = true;
	const bool bWriteSidecar = bPendingScreenshotWriteSidecar;
	bPendingScreenshotWriteSidecar = true;
	FPlaytestExtraState& Extra = GetExtraState(this);
	auto ResetParityMeta = [&Extra]()
	{
		Extra.ActiveParityBoard.Reset();
		Extra.ActiveParityBoardFile.Reset();
	};

	if (Extra.MotionPng && Extra.MotionPng->HasRequest())
	{
		HandleMotionScreenshot(InWidth, InHeight, InBitmap, bWriteSidecar);
		ResetParityMeta();
		return;
	}
	if (!IsValidScreenshotBitmap(InWidth, InHeight, InBitmap))
	{
		if (!PendingScreenshotPath.IsEmpty())
		{
			const TCHAR* Detail =
			    InBitmap.Num() == 0 ? TEXT("empty screenshot bitmap") : TEXT("invalid screenshot bitmap dimensions");
			RecordAssertionResult(FPaths::GetCleanFilename(PendingScreenshotPath), false, Detail);
		}
		ResetParityMeta();
		return;
	}
	if (PendingScreenshotPath.IsEmpty())
	{
		ResetParityMeta();
		return;
	}

	if (InWidth != ExpectedCaptureWidth || InHeight != ExpectedCaptureHeight)
	{
		UE_LOG(LogMurimGame, Warning,
		       TEXT("Swapchain screenshot dimensions %dx%d differed from requested %dx%d; using offscreen RHI capture "
		            "(no resampling)."),
		       InWidth, InHeight, ExpectedCaptureWidth, ExpectedCaptureHeight);
		bOffscreenSceneFallbackForCapture = true;
		if (!CaptureSceneAndUiOffscreenToPng(PendingScreenshotPath, ExpectedCaptureWidth, ExpectedCaptureHeight,
		                                     bWriteSidecar))
		{
			RecordAssertionResult(FPaths::GetCleanFilename(PendingScreenshotPath), false,
			                      FString::Printf(TEXT("screenshot size mismatch %dx%d != %dx%d"), InWidth, InHeight,
			                                      ExpectedCaptureWidth, ExpectedCaptureHeight));
		}
		ResetParityMeta();
		return;
	}

	SaveCapturedScreenshotPng(InWidth, InHeight, InBitmap, bWriteSidecar);
	ResetParityMeta();
}

void UMurimPlaytestHookSubsystem::SaveCapturedScreenshotPng(int32 InWidth, int32 InHeight,
                                                            const TArray<FColor>& InBitmap, bool bWriteSidecar)
{
	WorkingBitmap = InBitmap;
	for (FColor& Pixel : WorkingBitmap)
	{
		Pixel.A = 255;
	}

	WorkingPngBytes.Reset();
	FImageUtils::PNGCompressImageArray(InWidth, InHeight, WorkingBitmap, WorkingPngBytes);
	if (WorkingPngBytes.Num() == 0 || !FFileHelper::SaveArrayToFile(WorkingPngBytes, *PendingScreenshotPath))
	{
		RecordAssertionResult(FPaths::GetCleanFilename(PendingScreenshotPath), false, TEXT("PNG save failed"));
	}
	else if (bWriteSidecar && !WriteCaptureMetaSidecar(PendingScreenshotPath, InWidth, InHeight, false))
	{
		RecordAssertionResult(FPaths::GetCleanFilename(PendingScreenshotPath), false,
		                      TEXT("capture metadata write failed"));
	}
}

void UMurimPlaytestHookSubsystem::UnbindScreenshotDelegate()
{
	if (ScreenshotCapturedHandle.IsValid())
	{
		UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
		ScreenshotCapturedHandle.Reset();
	}
}

void UMurimPlaytestHookSubsystem::ResetCaptureState()
{
	FinishMotionPngQueue(false);
	UnbindScreenshotDelegate();
	bWaitingForScreenshot = false;
	bScreenshotCallbackCompleted = false;
	bPendingScreenshotWriteSidecar = true;
	bMotionPairPendingWait = false;
	bMotionPairPendingSecondCapture = false;
	PendingMotionPairSecondPath.Reset();
	PendingScreenshotPath.Reset();
	ScreenshotTimeoutFrames = 0;
	bRouteFollowingActive = false;
	ActiveRouteId.Reset();
	ActiveRouteOutputName.Reset();
	ActiveRouteWaypointsCm.Reset();
	ActiveRouteWaypointIndex = 0;
	ActiveRouteFrameCount = 0;
	ActiveRouteTrace.Reset();
	bContinuousRecordingActive = false;
	ContinuousRecordStem.Reset();
	ContinuousRecordDir.Reset();
	ContinuousRecordFrameIndex = 0;
	ContinuousRecordedFrames.Reset();
	RecordedCoverageEntries.Reset();
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (Extra.Diagnostics)
	{
		// In-flight render families can retain the extension until their frame finishes.
		Extra.Diagnostics->Deactivate();
		Extra.Diagnostics.Reset();
	}
	Extra.ActiveParityBoard.Reset();
	Extra.ActiveParityBoardFile.Reset();
}

void UMurimPlaytestHookSubsystem::ApplyCaptureCursorHidden(bool bHide)
{
	AMurimPlayerController* PC = ResolvePlayerController();
	if (!PC)
	{
		return;
	}
	if (bHide)
	{
		PC->SetShowMouseCursor(false);
		PC->CurrentMouseCursor = EMouseCursor::None;
		const bool bOffscreen = FSlateApplication::IsInitialized() && FSlateApplication::Get().IsRenderingOffScreen();
		const bool bNoCursorWarp = FParse::Param(FCommandLine::Get(), TEXT("MurimNoCursorWarp"));
		if (!MurimPlaytestTelemetry::ShouldSuppressCursorWarp(bScriptRunning, bOffscreen, bNoCursorWarp))
		{
			int32 ViewX = 0;
			int32 ViewY = 0;
			PC->GetViewportSize(ViewX, ViewY);
			PC->SetMouseLocation(ViewX > 0 ? ViewX / 2 : 960, ViewY > 0 ? ViewY / 2 : 540);
		}
		bCursorHiddenForCapture = true;
	}
	else
	{
		PC->SetShowMouseCursor(true);
		PC->CurrentMouseCursor = EMouseCursor::Default;
		bCursorHiddenForCapture = false;
	}
}

void UMurimPlaytestHookSubsystem::RecordAssertionResult(const FString& Name, bool bPassed, const FString& Detail)
{
	if (!bPassed)
	{
		bScriptPassed = false;
		if (bDevLogEnabled)
		{
			UE_LOG(LogMurimGame, Warning, TEXT("Playtest assertion failed: %s (%s)"), *Name, *Detail);
		}
	}
	AssertionLogLines.Add(FString::Printf(TEXT("%s: %s (%s)"), *Name, bPassed ? TEXT("PASS") : TEXT("FAIL"), *Detail));
}

void UMurimPlaytestHookSubsystem::FinalizeScriptRun(bool bAllPassed)
{
	bAllPassed = FinishMotionPngQueue(false) && bAllPassed;
	ApplyCaptureCursorHidden(false);
	if (GEngine && GEngine->GameViewport)
	{
		if (FSceneViewport* SceneVp = GEngine->GameViewport->GetGameViewport())
		{
			if (SceneVp->HasFixedSize())
			{
				SceneVp->SetFixedViewportSize(0, 0);
			}
		}
	}
	ResetCaptureState();
	bScriptRunning = false;
	bScriptPassed = bAllPassed;
	if (bDevLogEnabled)
	{
		UE_LOG(LogMurimGame, Display, TEXT("Playtest script finished: %s"), bAllPassed ? TEXT("PASS") : TEXT("FAIL"));
	}
	if (!bBatchModeActive)
	{
		if (!GIsAutomationTesting)
		{
			RestoreDiagnosticOverrides();
		}
		UnregisterRtTracker(this);
		return;
	}
	FinishBatchOrAdvance(bAllPassed);
}

void UMurimPlaytestHookSubsystem::FinishBatchOrAdvance(bool bAllPassed)
{
	++CompletedBatchScripts;
	bAllBatchScriptsPassed = bAllBatchScriptsPassed && bAllPassed;
	if (HasNextBatchScript())
	{
		ResetSessionForNextBatchScript();
		if (AdvanceToNextBatchScript())
		{
			return;
		}
	}
	RestoreDiagnosticOverrides();
	if (!HasNextBatchScript() && bDevLogEnabled)
	{
		UE_LOG(LogMurimGame, Display, TEXT("Playtest batch finished: %s (%d/%d)"),
		       bAllBatchScriptsPassed ? TEXT("PASS") : TEXT("FAIL"), CompletedBatchScripts, BatchScriptQueue.Num());
	}
	bBatchModeActive = false;
	if (AMurimGameMode* GM = ResolveGameMode())
	{
		GM->RequestQuit();
	}
}

void UMurimPlaytestHookSubsystem::InitializeDeterministicCaptureState()
{
	bCaptureDeterminismInitialized = true;
	if (AMurimGhostCamera* GhostCamera = ResolveGhostCamera())
	{
		if (GhostCamera->IsTitleDriftMode())
		{
			GhostCamera->SetTitleDriftMode(true, 0.0);
			if (AMurimPlayerController* PC = ResolvePlayerController())
			{
				if (APlayerCameraManager* CamMgr = PC->PlayerCameraManager)
				{
					CamMgr->UpdateCamera(0.0f);
					CamMgr->SetGameCameraCutThisFrame();
				}
			}
		}
	}
	ResetNiagaraDeterminism(true);
}

void UMurimPlaytestHookSubsystem::SeedDeterministicCaptureRng() const
{
	if (bDeterministicCapture)
	{
		FMath::RandInit(DeterministicCaptureSeed);
		FMath::SRandInit(DeterministicCaptureSeed);
	}
}

void UMurimPlaytestHookSubsystem::ResetNiagaraDeterminism(bool bReinitializeActive) const
{
	SeedDeterministicCaptureRng();

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	TInlineComponentArray<UNiagaraComponent*> NiagaraComps;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		NiagaraComps.Reset();
		Actor->GetComponents(NiagaraComps);
		for (UNiagaraComponent* Comp : NiagaraComps)
		{
			if (!Comp)
			{
				continue;
			}
			Comp->SetRandomSeedOffset(DeterministicCaptureSeed);
			if (bReinitializeActive && Comp->IsActive())
			{
				const bool bWasPaused = Comp->IsPaused();
				Comp->ReinitializeSystem();
				if (bWasPaused)
				{
					Comp->SetPaused(true);
				}
			}
		}
	}
}

namespace
{
void AppendTimeWeatherTelemetry(FJsonObject& Root, const UMurimTimeWeatherSubsystem* TW)
{
	if (!TW)
	{
		return;
	}
	Root.SetNumberField(TEXT("year"), TW->GetYear());
	Root.SetNumberField(TEXT("season"), static_cast<int32>(TW->GetSeason()));
	Root.SetNumberField(TEXT("day"), TW->GetDayOfSeason());
	Root.SetNumberField(TEXT("tickInDay"), TW->GetTickInDay());
	Root.SetNumberField(TEXT("totalTicks"), static_cast<double>(TW->GetClockModel().GetTotalTicks()));
	Root.SetBoolField(TEXT("paused"), TW->IsPaused());
	Root.SetNumberField(TEXT("weather"), static_cast<int32>(TW->GetDisplayWeather()));
	const FMurimWorldEnvironmentSnapshot& Env = TW->GetEnvironmentSnapshot();
	Root.SetNumberField(TEXT("puddleFill"), Env.PuddleFill);
	Root.SetNumberField(TEXT("snowCover"), Env.SnowCover);
	Root.SetNumberField(TEXT("morningMistWeight"), Env.MorningMistWeight);
	Root.SetNumberField(TEXT("sunbeamIntensity"), Env.SunbeamIntensity);
	Root.SetNumberField(TEXT("blossomPetalWeight"), Env.BlossomPetalWeight);
	Root.SetNumberField(TEXT("sunlitMoteWeight"), Env.SunlitMoteWeight);
	Root.SetNumberField(TEXT("fireflyWeight"), Env.FireflyWeight);
	Root.SetNumberField(TEXT("windGustStrength"), Env.WindGustStrength);
	Root.SetNumberField(TEXT("urbanLightWeight"), Env.UrbanLightWeight);
	Root.SetStringField(TEXT("district"), TW->GetCurrentDistrictDisplayName());
	Root.SetBoolField(TEXT("cameraSheltered"), TW->IsCameraSheltered());
}

void AppendWindSwayTelemetry(FJsonObject& Root)
{
	struct FMiSpec
	{
		const TCHAR* AssetPath;
		const TCHAR* JsonField;
	};
	static constexpr FMiSpec Specs[] = {
	    {MurimAssetPaths::FoliageDeciduousMi, TEXT("deciduousWindSwayMultiplier")},
	    {MurimAssetPaths::FoliageWillowMi, TEXT("willowWindSwayMultiplier")},
	    {MurimAssetPaths::FoliageBambooMi, TEXT("bambooWindSwayMultiplier")},
	};
	bool bAllWindMIs = true;
	for (const FMiSpec& Spec : Specs)
	{
		const FString PkgName = FPackageName::ObjectPathToPackageName(FString(Spec.AssetPath));
		float Multiplier = 0.0f;
		bool bReadOk = false;
		if (FPackageName::DoesPackageExist(PkgName))
		{
			if (const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, Spec.AssetPath))
			{
				bReadOk = Mat->GetScalarParameterValue(
				    FHashedMaterialParameterInfo(TEXT("WindSwayAmplitudeMultiplier")), Multiplier);
			}
		}
		if (bReadOk && FMath::IsFinite(Multiplier))
		{
			Root.SetNumberField(Spec.JsonField, Multiplier);
		}
		else
		{
			bAllWindMIs = false;
		}
	}
	Root.SetBoolField(TEXT("windSwayTelemetryAvailable"), bAllWindMIs);
}

void AppendPerfSummaryToJson(FJsonObject& Target, const UMurimPlaytestHookSubsystem::FMurimPerfSummary& Perf)
{
	Target.SetNumberField(TEXT("frameCount"), Perf.FrameCount);
	Target.SetNumberField(TEXT("validFrameSampleCount"), Perf.ValidFrameSampleCount);
	Target.SetNumberField(TEXT("validGpuSampleCount"), Perf.ValidGpuSampleCount);
	Target.SetNumberField(TEXT("viewportWidth"), Perf.ViewportWidth);
	Target.SetNumberField(TEXT("viewportHeight"), Perf.ViewportHeight);
	Target.SetNumberField(TEXT("backbufferWidth"), Perf.BackbufferWidth);
	Target.SetNumberField(TEXT("backbufferHeight"), Perf.BackbufferHeight);
	Target.SetNumberField(TEXT("screenPercentageActual"), Perf.ScreenPercentageActual);
	Target.SetStringField(TEXT("activeUpscalerRenderer"), Perf.ActiveUpscalerRenderer);
	Target.SetNumberField(TEXT("meanFrameMs"), Perf.MeanFrameMs);
	Target.SetNumberField(TEXT("p95FrameMs"), Perf.P95FrameMs);
	Target.SetNumberField(TEXT("peakFrameMs"), Perf.PeakFrameMs);
	Target.SetNumberField(TEXT("meanGameThreadMs"), Perf.MeanGameThreadMs);
	Target.SetNumberField(TEXT("meanRenderThreadMs"), Perf.MeanRenderThreadMs);
	Target.SetNumberField(TEXT("meanGpuMs"), Perf.MeanGpuMs);
	Target.SetNumberField(TEXT("peakDrawCalls"), Perf.PeakDrawCalls);
	Target.SetNumberField(TEXT("assetVramMiB"), Perf.AssetVramMiB);
	Target.SetNumberField(TEXT("peakTextureVramMiB"), Perf.PeakTextureVramMiB);
	Target.SetNumberField(TEXT("peakRenderTargetMiB"), Perf.PeakRenderTargetMiB);
	Target.SetNumberField(TEXT("naniteStreamingPoolMiB"), Perf.NaniteStreamingPoolMiB);
	Target.SetNumberField(TEXT("rvtPoolAllocatedMiB"), Perf.RvtPoolAllocatedMiB);
	Target.SetNumberField(TEXT("staticMeshGeometryMiB"), Perf.StaticMeshGeometryMiB);
	Target.SetNumberField(TEXT("residencyOverlapExcludedMiB"), Perf.ResidencyOverlapExcludedMiB);
	Target.SetNumberField(TEXT("totalReportedAssetResidencyMiB"), Perf.TotalReportedAssetResidencyMiB);
	MurimPlaytestTelemetry::AppendWallPerfSummaryToJson(Target, Perf.Wall);
}

/** Engine-reported process RAM at the moment the telemetry is written. */
void AppendPlatformMemoryToJson(FJsonObject& Target)
{
	const FPlatformMemoryStats Stats = FPlatformMemory::GetStats();
	constexpr double BytesPerMiB = 1024.0 * 1024.0;
	Target.SetNumberField(TEXT("usedPhysicalMiB"), static_cast<double>(Stats.UsedPhysical) / BytesPerMiB);
	Target.SetNumberField(TEXT("peakPhysicalMiB"), static_cast<double>(Stats.PeakUsedPhysical) / BytesPerMiB);
	Target.SetNumberField(TEXT("usedVirtualMiB"), static_cast<double>(Stats.UsedVirtual) / BytesPerMiB);
	Target.SetNumberField(TEXT("peakVirtualMiB"), static_cast<double>(Stats.PeakUsedVirtual) / BytesPerMiB);
}
} // namespace

namespace
{
void AppendCameraTelemetryFields(FJsonObject& Root, const AMurimGhostCamera* GhostCamera,
                                 const AMurimPlayerController* PC)
{
	if (GhostCamera)
	{
		const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
		Root.SetNumberField(TEXT("posXCm"), Pose.PositionCm.X);
		Root.SetNumberField(TEXT("posYCm"), Pose.PositionCm.Y);
		Root.SetNumberField(TEXT("posZCm"), Pose.PositionCm.Z);
		Root.SetNumberField(TEXT("yawDeg"), Pose.YawDeg);
		Root.SetNumberField(TEXT("pitchDeg"), Pose.PitchDeg);
		Root.SetNumberField(TEXT("activeSessionSpeedCmPerSec"), Pose.ActiveSessionSpeedCmPerSec);
	}
	if (PC)
	{
		const AActor* ViewTarget = PC->GetViewTarget();
		Root.SetStringField(TEXT("viewTarget"), ViewTarget ? ViewTarget->GetName() : TEXT("None"));
		if (const APlayerCameraManager* CamMgr = PC->PlayerCameraManager)
		{
			const FVector CamLoc = CamMgr->GetCameraLocation();
			const FRotator CamRot = CamMgr->GetCameraRotation();
			Root.SetNumberField(TEXT("cameraXCm"), CamLoc.X);
			Root.SetNumberField(TEXT("cameraYCm"), CamLoc.Y);
			Root.SetNumberField(TEXT("cameraZCm"), CamLoc.Z);
			Root.SetNumberField(TEXT("cameraPitchDeg"), CamRot.Pitch);
			Root.SetNumberField(TEXT("cameraYawDeg"), CamRot.Yaw);
		}
	}
}

void QueryPermanentResidencyStats(double& OutRvtMiB, double& OutRtMiB, double& OutNaniteMiB)
{
	OutRvtMiB = 0.0;
	OutRtMiB = 0.0;
	OutNaniteMiB = 0.0;
#if STATS
	if (!FTaskGraphInterface::IsRunning() || !FThreadStats::WillEverCollectData())
	{
		return;
	}
	int64 RvtBytes = 0;
	int64 RtBytes = 0;
	double NaniteTotalMB = 0.0;
	TArray<FStatMessage> PermanentStats;
	GetPermanentStats(PermanentStats);
	for (const FStatMessage& Msg : PermanentStats)
	{
		const FName Group = Msg.NameAndInfo.GetGroupName();
		const FName ShortName = Msg.NameAndInfo.GetShortName();
		if (Group == TEXT("STATGROUP_VirtualTextureMemory") && ShortName == TEXT("STAT_TotalPhysicalMemory"))
		{
			RvtBytes = Msg.GetValue_int64();
		}
		else if (Group == TEXT("STATGROUP_RHI") &&
		         (ShortName == TEXT("STAT_RenderTargetMemory2D") || ShortName == TEXT("STAT_RenderTargetMemory3D") ||
		          ShortName == TEXT("STAT_RenderTargetMemoryCube")))
		{
			RtBytes += Msg.GetValue_int64();
		}
		else if (Group == TEXT("STATGROUP_NaniteStreaming") &&
		         ShortName == TEXT("STAT_NaniteStreaming12_TotalPoolSizeMB"))
		{
			NaniteTotalMB = Msg.GetValue_double();
		}
	}
	OutRvtMiB = static_cast<double>(FMath::Max<int64>(0, RvtBytes)) / (1024.0 * 1024.0);
	OutRtMiB = static_cast<double>(FMath::Max<int64>(0, RtBytes)) / (1024.0 * 1024.0);
	OutNaniteMiB = FMath::Max(0.0, NaniteTotalMB);
#endif
}

double QueryRvtPoolMiBFromPoolDump()
{
	double DumpRvtKB = 0.0;
	FStringOutputDevice PoolLog;
	GRenderTargetPool.DumpMemoryUsage(PoolLog);
	TArray<FString> Lines;
	PoolLog.ParseIntoArrayLines(Lines);
	for (const FString& Line : Lines)
	{
		if (!Line.Contains(TEXT("VirtualTexture_Physical")))
		{
			continue;
		}
		const FString Trimmed = Line.TrimStart();
		double KbVal = 0.0;
		if (LexTryParseString(KbVal, *Trimmed.Left(Trimmed.Find(TEXT(" ")))))
		{
			DumpRvtKB += FMath::Max(0.0, KbVal);
		}
	}
	return DumpRvtKB / 1024.0;
}

void RequestViewportResizeOnce(int32 TargetW, int32 TargetH)
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	if (TSharedPtr<SWindow> Win = GEngine->GameViewport->GetWindow())
	{
		const float Dpi = FMath::Max(0.5f, Win->GetDPIScaleFactor());
		Win->Resize(FVector2D(static_cast<float>(TargetW) / Dpi, static_cast<float>(TargetH) / Dpi));
	}
	if (FSceneViewport* SceneVp = GEngine->GameViewport->GetGameViewport())
	{
		SceneVp->SetFixedViewportSize(static_cast<uint32>(TargetW), static_cast<uint32>(TargetH));
	}
}
} // namespace

void UMurimPlaytestHookSubsystem::AppendMaterialAuditFields(FJsonObject& Root) const
{
	const FPlaytestExtraState* Extra = GetExtraStateRegistry().Find(this);
	const int32 MissingCount = Extra ? Extra->LastMissingMaterialCount : -1;
	Root.SetNumberField(TEXT("missingMaterialCount"), MissingCount);
	TArray<TSharedPtr<FJsonValue>> Entries;
	if (Extra)
	{
		Entries.Reserve(Extra->LastMissingMaterials.Num());
		for (const FString& Entry : Extra->LastMissingMaterials)
		{
			Entries.Add(MakeShared<FJsonValueString>(Entry));
		}
	}
	Root.SetArrayField(TEXT("missingMaterials"), Entries);
}

void UMurimPlaytestHookSubsystem::AppendSessionHeroAndAuditTelemetry(FJsonObject& Root) const
{
	const AMurimGameMode* GM = ResolveGameMode();
	const FPlaytestExtraState* Extra = GetExtraStateRegistry().Find(this);
	const int32 StuckCount = Extra ? Extra->HeroWatchdog.StuckEventCount : 0;
	const double TotalTravelCm = Extra ? Extra->HeroWatchdog.TotalTravelCm : 0.0;

	Root.SetStringField(TEXT("sessionState"),
	                    GM ? MurimPlaytestTelemetry::SessionStateToString(GM->GetSessionState()) : TEXT("Unknown"));
	Root.SetStringField(TEXT("playMode"),
	                    GM ? MurimPlaytestTelemetry::PlayModeToString(GM->GetPlayMode()) : TEXT("Inspection"));
	Root.SetNumberField(TEXT("stuckEventCount"), StuckCount);

	const AMurimHeroCharacter* Hero = (GM && GM->IsHeroActive()) ? GM->GetHero() : nullptr;
	const FVector Feet = Hero ? Hero->GetFeetCm() : FVector::ZeroVector;
	const TSharedRef<FJsonObject> HeroObj = MakeShared<FJsonObject>();
	HeroObj->SetBoolField(TEXT("active"), Hero != nullptr);
	HeroObj->SetBoolField(TEXT("hasBody"), Hero && Hero->GetMesh() && Hero->GetMesh()->GetSkeletalMeshAsset() != nullptr);
	HeroObj->SetBoolField(TEXT("grounded"), Hero ? Hero->GetMotion().bGrounded : false);
	HeroObj->SetNumberField(TEXT("rescues"), Hero ? Hero->GetRescueCount() : 0);
	HeroObj->SetNumberField(TEXT("xCm"), Feet.X);
	HeroObj->SetNumberField(TEXT("yCm"), Feet.Y);
	HeroObj->SetNumberField(TEXT("zCm"), Feet.Z);
	HeroObj->SetNumberField(TEXT("speedCmPerSec"), Hero ? Hero->GetMotion().SpeedCmPerSec : 0.0);
	HeroObj->SetNumberField(TEXT("totalTravelCm"), TotalTravelCm);
	HeroObj->SetNumberField(TEXT("stuckEventCount"), StuckCount);
	Root.SetObjectField(TEXT("hero"), HeroObj);

	AppendMaterialAuditFields(Root);

	TArray<TSharedPtr<FJsonValue>> AssertionsJson;
	AssertionsJson.Reserve(AssertionLogLines.Num());
	for (const FString& Line : AssertionLogLines)
	{
		AssertionsJson.Add(MakeShared<FJsonValueString>(Line));
	}
	Root.SetArrayField(TEXT("assertions"), AssertionsJson);
}

FString UMurimPlaytestHookSubsystem::BuildSanitizedTelemetryJson(const FString& CheckId) const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("checkId"), CheckId);
	Root->SetBoolField(TEXT("passed"), bScriptPassed);

	const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather();
	const AMurimGhostCamera* GhostCamera = ResolveGhostCamera();
	AppendTimeWeatherTelemetry(*Root, TW);
	AppendGraphicsAndCameraTelemetry(*Root);
	if (CheckId == TEXT("PT-14"))
	{
		AppendWindSwayTelemetry(*Root);
	}
	AppendCameraTelemetryFields(*Root, GhostCamera, ResolvePlayerController());
	AppendSessionHeroAndAuditTelemetry(*Root);

	const FMurimPerfSummary Perf = BuildPerfSummary();
	AppendPerfSummaryToJson(*Root, Perf);
	AppendPlatformMemoryToJson(*Root);

	TArray<TSharedPtr<FJsonValue>> WindowsJson;
	for (const FMurimPerfWindowRecord& WinRec : RecordedPerfWindows)
	{
		TSharedRef<FJsonObject> WinObj = MakeShared<FJsonObject>();
		WinObj->SetStringField(TEXT("name"), WinRec.Name);
		WinObj->SetNumberField(TEXT("season"), WinRec.Season);
		WinObj->SetNumberField(TEXT("weather"), WinRec.Weather);
		WinObj->SetNumberField(TEXT("flightSpeedCmPerSec"), WinRec.FlightSpeedCmPerSec);
		AppendPerfSummaryToJson(*WinObj, WinRec.Summary);
		WindowsJson.Add(MakeShared<FJsonValueObject>(WinObj));
	}
	if (WindowsJson.Num() == 0 && CheckId == TEXT("PT-15"))
	{
		TSharedRef<FJsonObject> WinObj = MakeShared<FJsonObject>();
		WinObj->SetStringField(TEXT("name"), TEXT("aggregate"));
		WinObj->SetNumberField(TEXT("season"), TW ? static_cast<int32>(TW->GetSeason()) : 0);
		WinObj->SetNumberField(TEXT("weather"), TW ? static_cast<int32>(TW->GetDisplayWeather()) : 0);
		WinObj->SetNumberField(TEXT("flightSpeedCmPerSec"),
		                       GhostCamera ? GhostCamera->GetPose().ActiveSessionSpeedCmPerSec : 600.0);
		AppendPerfSummaryToJson(*WinObj, Perf);
		WindowsJson.Add(MakeShared<FJsonValueObject>(WinObj));
	}
	Root->SetArrayField(TEXT("windows"), WindowsJson);

	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	return OutJson;
}

namespace
{
void FRtCpuTracker::OnEndFrameRT()
{
	const double NowCpuSec = QueryCurrentThreadCpuSeconds();
	if (NowCpuSec < 0.0)
	{
		bNextFrameSampled = false;
		return;
	}
	if (bNextFrameSampled && LastSampleCpuSec >= 0.0 && NowCpuSec >= LastSampleCpuSec)
	{
		AccumulatedActiveCpuSec += (NowCpuSec - LastSampleCpuSec);
		++SampledRtFrames;
	}
	LastSampleCpuSec = NowCpuSec;
	bNextFrameSampled = false;
}
} // namespace

UMurimPlaytestHookSubsystem::FMurimResidencySnapshot
UMurimPlaytestHookSubsystem::QueryEngineResidencySnapshot(double PeakNonStreamingMiB, double PeakRtMiB) const
{
	FMurimResidencySnapshot Out;
	double StatsRvtMiB = 0.0;
	double StatsRtMiB = 0.0;
	double StatsNaniteMiB = 0.0;
	QueryPermanentResidencyStats(StatsRvtMiB, StatsRtMiB, StatsNaniteMiB);

	Out.RvtPoolAllocatedMiB = (StatsRvtMiB > 0.0) ? StatsRvtMiB : QueryRvtPoolMiBFromPoolDump();
	CachedRvtPoolAllocatedMiB = Out.RvtPoolAllocatedMiB;
	Out.NaniteStreamingPoolMiB = StatsNaniteMiB;

	const double EffectiveRtMiB = FMath::Max(PeakRtMiB, StatsRtMiB);
	Out.RenderTargetStatsMiB = EffectiveRtMiB;
	Out.StaticMeshGeometryMiB = static_cast<double>(ComputeNonNaniteStaticMeshGeometryBytes()) / (1024.0 * 1024.0);
	Out.ResidencyOverlapExcludedMiB = FMath::Min(PeakNonStreamingMiB, EffectiveRtMiB + Out.RvtPoolAllocatedMiB);
	return Out;
}

void UMurimPlaytestHookSubsystem::QueryCurrentRenderDimensions(FIntPoint& OutViewport, FIntPoint& OutBackbuffer,
                                                               double& OutScreenPct) const
{
	OutViewport = FIntPoint::ZeroValue;
	OutBackbuffer = FIntPoint::ZeroValue;
	OutScreenPct = 100.0;

	if (GEngine && GEngine->GameViewport)
	{
		FVector2D VpSize(0.0, 0.0);
		GEngine->GameViewport->GetViewportSize(VpSize);
		OutViewport = FIntPoint(FMath::RoundToInt(VpSize.X), FMath::RoundToInt(VpSize.Y));
		if (const FSceneViewport* SceneVp = GEngine->GameViewport->GetGameViewport())
		{
			OutBackbuffer = SceneVp->GetRenderTargetTextureSizeXY();
		}
	}
	if (const IConsoleVariable* PctVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")))
	{
		const float Pct = PctVar->GetFloat();
		OutScreenPct = (FMath::IsFinite(Pct) && Pct > 0.0f) ? static_cast<double>(Pct) : 100.0;
	}
}

bool UMurimPlaytestHookSubsystem::EnsureCaptureResolutionSettled()
{
	if (bOffscreenSceneFallbackForCapture)
	{
		return true;
	}
	FIntPoint Viewport(0, 0);
	FIntPoint Backbuffer(0, 0);
	double ScreenPct = 100.0;
	QueryCurrentRenderDimensions(Viewport, Backbuffer, ScreenPct);

	const FIntPoint Expected(ExpectedCaptureWidth, ExpectedCaptureHeight);
	const bool bMatches = (Viewport == Expected && Backbuffer == Expected);
	const bool bStable = (Viewport == LastObservedViewportSize && Backbuffer == LastObservedBackbufferSize);
	ConsecutiveSettledFrames = bMatches ? (bStable ? ConsecutiveSettledFrames + 1 : 1) : 0;
	LastObservedViewportSize = Viewport;
	LastObservedBackbufferSize = Backbuffer;

	if (ConsecutiveSettledFrames >= MinConsecutiveSettledFrames)
	{
		return true;
	}
	if (ResolutionSettleWaitFrames == 0)
	{
		RequestViewportResizeOnce(ExpectedCaptureWidth, ExpectedCaptureHeight);
	}
	++ResolutionSettleWaitFrames;
	if (ResolutionSettleWaitFrames >= 45)
	{
		bOffscreenSceneFallbackForCapture = true;
		return true;
	}
	return false;
}

void UMurimPlaytestHookSubsystem::BeginPerfWindow(const FString& WindowName)
{
	if (bActivePerfWindow)
	{
		EndPerfWindow();
	}
	EnsureRtTrackerRegistered(this);
	if (IsInGameThread() && GIsThreadedRendering && FindRtTracker(this).IsValid())
	{
		FlushRenderingCommands();
	}
	bActivePerfWindow = true;
	ActivePerfWindowName = WindowName;
	ActiveWindowAccum = FMurimPerfAccum{};
	ActiveWindowStartRtFrames = 0;
	ActiveWindowStartRtSec = 0.0;
	if (const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = FindRtTracker(this))
	{
		ActiveWindowStartRtFrames = Tracker->SampledRtFrames;
		ActiveWindowStartRtSec = Tracker->AccumulatedActiveCpuSec;
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	if (!Extra.ActiveWindowWallAccum)
	{
		Extra.ActiveWindowWallAccum = MakeUnique<FMurimWallPerfAccum>();
	}
	Extra.ActiveWindowWallAccum->Reset();
	SampleMemoryNowIntoAccum(Extra.ActiveWindowWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	if (Extra.PerfWallAccum && !Extra.PerfWallAccum->bHasMemoryBaseline)
	{
		SampleMemoryNowIntoAccum(Extra.PerfWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	}
	ResetWallPerfAnchors();
}

void UMurimPlaytestHookSubsystem::EndPerfWindow()
{
	if (!bActivePerfWindow)
	{
		return;
	}
	if (IsInGameThread() && GIsThreadedRendering && FindRtTracker(this).IsValid())
	{
		FlushRenderingCommands();
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	SampleMemoryNowIntoAccum(Extra.ActiveWindowWallAccum.Get(), CachedRvtPoolAllocatedMiB);
	int32 DeltaRtFrames = -1;
	double DeltaRtSec = -1.0;
	if (const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = FindRtTracker(this))
	{
		DeltaRtFrames = FMath::Max(0, Tracker->SampledRtFrames - ActiveWindowStartRtFrames);
		DeltaRtSec = FMath::Max(0.0, Tracker->AccumulatedActiveCpuSec - ActiveWindowStartRtSec);
	}
	FMurimPerfWindowRecord Rec;
	Rec.Name = ActivePerfWindowName;
	if (const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
	{
		Rec.Season = static_cast<int32>(TW->GetSeason());
		Rec.Weather = static_cast<int32>(TW->GetDisplayWeather());
	}
	if (const AMurimGhostCamera* GhostCamera = ResolveGhostCamera())
	{
		Rec.FlightSpeedCmPerSec = GhostCamera->GetPose().ActiveSessionSpeedCmPerSec;
	}
	Rec.Summary = BuildPerfSummaryFromAccum(ActiveWindowAccum, DeltaRtFrames, DeltaRtSec, true);
	RecordedPerfWindows.Add(MoveTemp(Rec));
	bActivePerfWindow = false;
	ActivePerfWindowName.Reset();
	ResetWallPerfAnchors();
}

UTextureRenderTarget2D* UMurimPlaytestHookSubsystem::EnsureCachedOffscreenSceneRT(int32 TargetW, int32 TargetH)
{
	if (TargetW <= 0 || TargetH <= 0)
	{
		return nullptr;
	}
	if (!IsValid(CachedOffscreenSceneRT) || CachedOffscreenSceneRT->SizeX != TargetW ||
	    CachedOffscreenSceneRT->SizeY != TargetH)
	{
		if (IsValid(CachedOffscreenSceneRT))
		{
			CachedOffscreenSceneRT->ReleaseResource();
			CachedOffscreenSceneRT = nullptr;
		}
		UTextureRenderTarget2D* SceneRT = NewObject<UTextureRenderTarget2D>(this);
		SceneRT->RenderTargetFormat = RTF_RGBA8;
		SceneRT->ClearColor = FLinearColor::Black;
		SceneRT->InitAutoFormat(TargetW, TargetH);
		SceneRT->UpdateResourceImmediate(true);
		CachedOffscreenSceneRT = SceneRT;
	}
	return CachedOffscreenSceneRT.Get();
}

UTextureRenderTarget2D* UMurimPlaytestHookSubsystem::EnsureCachedOffscreenUiRT(int32 TargetW, int32 TargetH)
{
	if (TargetW <= 0 || TargetH <= 0)
	{
		return nullptr;
	}
	if (!IsValid(CachedOffscreenUiRT) || CachedOffscreenUiRT->SizeX != TargetW || CachedOffscreenUiRT->SizeY != TargetH)
	{
		if (IsValid(CachedOffscreenUiRT))
		{
			CachedOffscreenUiRT->ReleaseResource();
			CachedOffscreenUiRT = nullptr;
		}
		UTextureRenderTarget2D* UiRT = NewObject<UTextureRenderTarget2D>(this);
		UiRT->RenderTargetFormat = RTF_RGBA8;
		UiRT->ClearColor = FLinearColor(0.0f, 0.0f, 0.0f, 0.0f);
		UiRT->InitAutoFormat(TargetW, TargetH);
		UiRT->UpdateResourceImmediate(true);
		CachedOffscreenUiRT = UiRT;
	}
	return CachedOffscreenUiRT.Get();
}

bool UMurimPlaytestHookSubsystem::CaptureUiWidgetOffscreenToPng(const FString& OutPath, int32 TargetW, int32 TargetH)
{
	if (TargetW <= 0 || TargetH <= 0 || OutPath.IsEmpty())
	{
		return false;
	}
	UWorld* World = GetWorld();
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	UMurimSettingsModalWidget* Modal = UI ? UI->GetSettingsModalWidget() : nullptr;
	if (!Modal)
	{
		return false;
	}

	UTextureRenderTarget2D* UiRT = EnsureCachedOffscreenUiRT(TargetW, TargetH);
	TArray<FColor> Bitmap;
	if (!RenderUserWidgetToBitmap(World, UiRT, Modal, TargetW, TargetH, FLinearColor(0.06f, 0.055f, 0.05f, 1.0f),
	                              Bitmap))
	{
		return false;
	}
	for (FColor& Px : Bitmap)
	{
		Px.A = 255;
	}
	CompositeModalCursorOffscreen(World, UiRT, ResolveGameMode(), GetExtraState(this), FIntPoint(TargetW, TargetH),
	                              Bitmap);

	const FString OutDir = FPaths::GetPath(OutPath);
	if (!OutDir.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*OutDir, true);
	}
	TArray64<uint8> PngBytes;
	FImageUtils::PNGCompressImageArray(TargetW, TargetH, Bitmap, PngBytes);
	if (PngBytes.Num() == 0 || !FFileHelper::SaveArrayToFile(PngBytes, *OutPath))
	{
		return false;
	}
	return WriteCaptureMetaSidecar(OutPath, TargetW, TargetH, true);
}

namespace
{
void CompositeVisibleUiWidgets(UWorld* World, UTextureRenderTarget2D* UiRT, int32 TargetW, int32 TargetH,
                               TArray<FColor>& InOutSceneBitmap)
{
	UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	if (!UI || !UiRT)
	{
		return;
	}
	const UMurimUISubsystem* ConstUI = UI;
	const UUserWidget* OrderedWidgets[] = {
	    ConstUI->GetTitleScreenWidget(),   ConstUI->GetHudBarWidget(),    ConstUI->GetCompassWidget(),
	    ConstUI->GetReticlePromptWidget(), ConstUI->GetPauseMenuWidget(), ConstUI->GetPassTimeModalWidget(),
	    ConstUI->GetSettingsModalWidget(),
	};
	for (const UUserWidget* ConstWidget : OrderedWidgets)
	{
		UUserWidget* Widget = const_cast<UUserWidget*>(ConstWidget);
		if (!Widget || Widget->GetVisibility() == ESlateVisibility::Collapsed ||
		    Widget->GetVisibility() == ESlateVisibility::Hidden)
		{
			continue;
		}
		UKismetRenderingLibrary::ClearRenderTarget2D(World, UiRT, FLinearColor(0.0f, 0.0f, 0.0f, 0.0f));

		TSharedRef<SWidget> SlateRoot = Widget->TakeWidget();
		SlateRoot->SlatePrepass(1.0f);
		FWidgetRenderer Renderer(true, false);
		Renderer.DrawWidget(UiRT, SlateRoot, 1.0f, FVector2D(TargetW, TargetH), 0.0f);
		FlushRenderingCommands();

		TArray<FColor> UiBitmap;
		if (FTextureRenderTargetResource* UiRes = UiRT->GameThread_GetRenderTargetResource();
		    UiRes && UiRes->ReadPixels(UiBitmap) && UiBitmap.Num() == TargetW * TargetH)
		{
			BlendUiLayerOntoScene(InOutSceneBitmap, UiBitmap);
		}
	}
}

bool SaveRgbaBitmapAsPng(const FString& OutPath, int32 TargetW, int32 TargetH, const TArray<FColor>& Bitmap)
{
	const FString OutDir = FPaths::GetPath(OutPath);
	if (!OutDir.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*OutDir, true);
	}
	TArray64<uint8> PngBytes;
	FImageUtils::PNGCompressImageArray(TargetW, TargetH, Bitmap, PngBytes);
	return PngBytes.Num() > 0 && FFileHelper::SaveArrayToFile(PngBytes, *OutPath);
}

TSharedRef<FJsonObject> BuildMetaCameraPoseObject(const AMurimGhostCamera* GhostCamera,
                                                  const AMurimPlayerController* PC)
{
	TSharedRef<FJsonObject> CamObj = MakeShared<FJsonObject>();
	if (GhostCamera)
	{
		const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
		CamObj->SetNumberField(TEXT("posXCm"), Pose.PositionCm.X);
		CamObj->SetNumberField(TEXT("posYCm"), Pose.PositionCm.Y);
		CamObj->SetNumberField(TEXT("posZCm"), Pose.PositionCm.Z);
		CamObj->SetNumberField(TEXT("yawDeg"), Pose.YawDeg);
		CamObj->SetNumberField(TEXT("pitchDeg"), Pose.PitchDeg);
		CamObj->SetNumberField(TEXT("activeSessionSpeedCmPerSec"), Pose.ActiveSessionSpeedCmPerSec);
	}
	if (PC && PC->PlayerCameraManager)
	{
		const FVector EyeLoc = PC->PlayerCameraManager->GetCameraLocation();
		const FRotator EyeRot = PC->PlayerCameraManager->GetCameraRotation();
		CamObj->SetNumberField(TEXT("eyeXCm"), EyeLoc.X);
		CamObj->SetNumberField(TEXT("eyeYCm"), EyeLoc.Y);
		CamObj->SetNumberField(TEXT("eyeZCm"), EyeLoc.Z);
		CamObj->SetNumberField(TEXT("eyeYawDeg"), EyeRot.Yaw);
		CamObj->SetNumberField(TEXT("eyePitchDeg"), EyeRot.Pitch);
		CamObj->SetNumberField(TEXT("eyeRollDeg"), EyeRot.Roll);
		CamObj->SetNumberField(TEXT("fovDeg"), PC->PlayerCameraManager->GetFOVAngle());
	}
	return CamObj;
}

void BuildMetaClockAndWeatherObjects(const UMurimTimeWeatherSubsystem* TW, TSharedRef<FJsonObject>& OutClock,
                                     TSharedRef<FJsonObject>& OutWeather)
{
	if (!TW)
	{
		return;
	}
	OutClock->SetNumberField(TEXT("year"), TW->GetYear());
	OutClock->SetNumberField(TEXT("season"), static_cast<int32>(TW->GetSeason()));
	OutClock->SetNumberField(TEXT("day"), TW->GetDayOfSeason());
	OutClock->SetNumberField(TEXT("tickInDay"), TW->GetTickInDay());
	OutClock->SetBoolField(TEXT("paused"), TW->IsPaused());

	const FMurimWorldEnvironmentSnapshot& Env = TW->GetEnvironmentSnapshot();
	const FMurimWeatherSeasonModel& Weather = TW->GetWeatherModel();
	const int32 Duration = Weather.GetConfig().WeatherBlendTicks;
	const double BlendAlpha =
	    Weather.IsBlending() && Duration > 0 ? static_cast<double>(Weather.GetBlendTickCounter()) / Duration : 1.0;
	OutWeather->SetStringField(TEXT("state"), WeatherStateToString(TW->GetDisplayWeather()));
	OutWeather->SetStringField(TEXT("currentState"), WeatherStateToString(Weather.GetCurrentWeather()));
	OutWeather->SetStringField(TEXT("targetState"), WeatherStateToString(Weather.GetTargetWeather()));
	OutWeather->SetNumberField(TEXT("blendTicks"), Weather.GetBlendTickCounter());
	OutWeather->SetNumberField(TEXT("blendDurationTicks"), Duration);
	OutWeather->SetNumberField(TEXT("holdTicksRemaining"), Weather.GetHoldTicksRemaining());
	OutWeather->SetNumberField(TEXT("blendAlpha"), FMath::Clamp(BlendAlpha, 0.0, 1.0));
	OutWeather->SetNumberField(TEXT("rain"), Env.RainIntensity);
	OutWeather->SetNumberField(TEXT("snow"), Env.SnowIntensity);
	OutWeather->SetNumberField(TEXT("mist"), Env.MistDensity);
	OutWeather->SetNumberField(TEXT("morningMistWeight"), Env.MorningMistWeight);
	OutWeather->SetNumberField(TEXT("windX"), Env.WindDirection.X);
	OutWeather->SetNumberField(TEXT("windY"), Env.WindDirection.Y);
	OutWeather->SetNumberField(TEXT("windStrength"), Env.WindStrength);
	OutWeather->SetNumberField(TEXT("windGustStrength"), Env.WindGustStrength);
	OutWeather->SetNumberField(TEXT("windTime"), Env.WindTime);
	// Shuangjin's material inputs can differ from the simulation, particularly in rain.
	OutWeather->SetNumberField(TEXT("simWetness"), Env.Wetness);
	OutWeather->SetNumberField(TEXT("simPuddle"), Env.PuddleFill);
	OutWeather->SetNumberField(TEXT("materialWindGustStrength"), TW->GetMpcParameterSnapshot().WindGustStrength);
}

void AppendWeatherHistory(FJsonObject& Root, const FPlaytestExtraState& Extra)
{
	TArray<TSharedPtr<FJsonValue>> History;
	for (const FObservedWeather& Sample : Extra.WeatherHistory)
	{
		const TSharedRef<FJsonObject> Entry = MakeShared<FJsonObject>();
		Entry->SetNumberField(TEXT("frameId"), static_cast<double>(Sample.Frame));
		Entry->SetNumberField(TEXT("tickInDay"), Sample.TickInDay);
		Entry->SetStringField(TEXT("currentState"), WeatherStateToString(Sample.Current));
		Entry->SetStringField(TEXT("targetState"), WeatherStateToString(Sample.Target));
		Entry->SetBoolField(TEXT("forcedWeather"), Sample.bForced);
		Entry->SetNumberField(TEXT("simWetness"), Sample.Wetness);
		Entry->SetNumberField(TEXT("simPuddle"), Sample.Puddle);
		History.Add(MakeShared<FJsonValueObject>(Entry));
	}
	Root.SetArrayField(TEXT("weatherHistory"), History);
	Root.SetBoolField(TEXT("weatherHistoryTruncated"), Extra.bWeatherHistoryTruncated);
}

void AppendInspectionActorPose(FJsonObject& Root, const AMurimGhostCamera* Ghost)
{
	if (!Ghost)
	{
		return;
	}
	const FVector Location = Ghost->GetActorLocation();
	const FRotator Rotation = Ghost->GetActorRotation();
	const TSharedRef<FJsonObject> Actor = MakeShared<FJsonObject>();
	Actor->SetStringField(TEXT("kind"), TEXT("ghostCamera"));
	Actor->SetNumberField(TEXT("xCm"), Location.X);
	Actor->SetNumberField(TEXT("yCm"), Location.Y);
	Actor->SetNumberField(TEXT("zCm"), Location.Z);
	Actor->SetNumberField(TEXT("yawDeg"), Rotation.Yaw);
	Actor->SetNumberField(TEXT("pitchDeg"), Rotation.Pitch);
	Actor->SetNumberField(TEXT("rollDeg"), Rotation.Roll);
	Root.SetObjectField(TEXT("actorPose"), Actor);
	// A ghost camera is not a playable character with a shoulder rig.
	Root.SetField(TEXT("shoulderDistanceCm"), MakeShared<FJsonValueNull>());
}

const TCHAR* HeroGaitToString(EMurimHeroGait Gait)
{
	static constexpr const TCHAR* Names[] = {TEXT("Idle"), TEXT("Walk"), TEXT("Jog"), TEXT("Sprint")};
	const uint8 Index = static_cast<uint8>(Gait);
	return Index < UE_ARRAY_COUNT(Names) ? Names[Index] : TEXT("Idle");
}

const TCHAR* HeroPhaseToString(EMurimHeroPhase Phase)
{
	static constexpr const TCHAR* Names[] = {TEXT("Idle"),  TEXT("Start"), TEXT("Steady"), TEXT("Stop"),
	                                         TEXT("Pivot"), TEXT("Rise"),  TEXT("Fall"),   TEXT("Land")};
	const uint8 Index = static_cast<uint8>(Phase);
	return Index < UE_ARRAY_COUNT(Names) ? Names[Index] : TEXT("Idle");
}

void AppendSessionAndStreamingMeta(FJsonObject& Root, const AMurimGameMode* GM, const UWorld* World)
{
	if (GM)
	{
		Root.SetStringField(TEXT("sessionState"), MurimPlaytestTelemetry::SessionStateToString(GM->GetSessionState()));
		Root.SetStringField(TEXT("playMode"), MurimPlaytestTelemetry::PlayModeToString(GM->GetPlayMode()));
		Root.SetBoolField(TEXT("hudHidden"), GM->IsHudHidden());
	}
	Root.SetBoolField(TEXT("naniteAsyncBusy"), QueryNaniteAsyncBusy(IsCrossingsCityWorld(World)));
	Root.SetNumberField(TEXT("wantingTextures"), QueryWantingTextures());
}

// Where the body stands and how it moves, so that a scripted walk can prove that the hero walked.
void AppendHeroPose(FJsonObject& Root, const AMurimHeroCharacter& Hero, const FPlaytestExtraState& Extra)
{
	const FVector Feet = Hero.GetFeetCm();
	const FMurimHeroMotion& Motion = Hero.GetMotion();
	const TSharedRef<FJsonObject> Actor = MakeShared<FJsonObject>();
	Actor->SetStringField(TEXT("kind"), TEXT("hero"));
	Actor->SetNumberField(TEXT("xCm"), Feet.X);
	Actor->SetNumberField(TEXT("yCm"), Feet.Y);
	Actor->SetNumberField(TEXT("zCm"), Feet.Z);
	Actor->SetNumberField(TEXT("yawDeg"), Motion.FacingYawDeg);
	Actor->SetNumberField(TEXT("speedCmPerSec"), Motion.SpeedCmPerSec);
	Actor->SetBoolField(TEXT("grounded"), Motion.bGrounded);
	Actor->SetBoolField(TEXT("hasBody"), Hero.GetMesh() && Hero.GetMesh()->GetSkeletalMeshAsset());
	Actor->SetNumberField(TEXT("rescues"), Hero.GetRescueCount());
	Actor->SetStringField(TEXT("gait"), HeroGaitToString(Motion.Gait));
	Actor->SetStringField(TEXT("phase"), HeroPhaseToString(Motion.Phase));
	Actor->SetBoolField(TEXT("onStairs"), Motion.bStairs);
	Actor->SetBoolField(TEXT("walkToggled"), Motion.bWalkToggled);
	Actor->SetNumberField(TEXT("stuckEvents"), Extra.HeroWatchdog.StuckEventCount);
	Actor->SetNumberField(TEXT("totalTravelCm"), Extra.HeroWatchdog.TotalTravelCm);
	const AMurimDoorActor* TargetDoor = Hero.GetTargetDoorActor();
	Actor->SetStringField(TEXT("doorTargetId"), TargetDoor ? TargetDoor->GetDoorId() : FString());
	if (const UMurimHeroCameraComponent* HeroCam = Hero.GetHeroCamera())
	{
		const FMurimHeroCameraPose& CamPose = HeroCam->GetPose();
		Actor->SetNumberField(TEXT("shoulderSideOffsetCm"), CamPose.SideOffsetCm);
		Actor->SetNumberField(TEXT("cameraWantedDistanceCm"), CamPose.WantedDistanceCm);
		Actor->SetBoolField(TEXT("cameraPulledIn"), CamPose.bPulledIn);
		Actor->SetNumberField(TEXT("heroOpacity"), CamPose.HeroOpacity);
		Actor->SetBoolField(TEXT("leftShoulder"), CamPose.SideOffsetCm < 0.0);
		Root.SetNumberField(TEXT("shoulderDistanceCm"), CamPose.DistanceCm);
	}
	else
	{
		Root.SetField(TEXT("shoulderDistanceCm"), MakeShared<FJsonValueNull>());
	}
	Root.SetObjectField(TEXT("actorPose"), Actor);
}

void AppendViewerPose(FJsonObject& Root, const AMurimGameMode* Mode, const AMurimGhostCamera* Ghost,
                      const AMurimPlayerController* PC, const FPlaytestExtraState& Extra)
{
	const AMurimHeroCharacter* const Hero = Mode && Mode->IsHeroActive() ? Mode->GetHero() : nullptr;
	// The parked free camera says nothing about a picture taken over the hero's shoulder.
	Root.SetObjectField(TEXT("cameraPose"), BuildMetaCameraPoseObject(Hero ? nullptr : Ghost, PC));
	if (Hero)
	{
		AppendHeroPose(Root, *Hero, Extra);
	}
	else
	{
		AppendInspectionActorPose(Root, Ghost);
	}
}

TArray<TSharedPtr<FJsonValue>> DirectionJson(const FVector& Direction)
{
	return {MakeShared<FJsonValueNumber>(Direction.X), MakeShared<FJsonValueNumber>(Direction.Y),
	        MakeShared<FJsonValueNumber>(Direction.Z)};
}

const TCHAR* CaptureMethod(bool bUiOnly, bool bSceneCapture, bool bOffscreen)
{
	if (bUiOnly)
	{
		return TEXT("uiOnly");
	}
	if (bSceneCapture)
	{
		return TEXT("sceneCapture");
	}
	return bOffscreen ? TEXT("offscreenViewport") : TEXT("playerViewport");
}

void AppendExposure(FJsonObject& Root, const FSceneView& View)
{
	const auto& Post = View.FinalPostProcessSettings;
	const TSharedRef<FJsonObject> Adaptation = MakeShared<FJsonObject>();
	Adaptation->SetBoolField(TEXT("enabled"), View.Family->EngineShowFlags.EyeAdaptation);
	Adaptation->SetNumberField(TEXT("method"), static_cast<int32>(Post.AutoExposureMethod.GetValue()));
	Adaptation->SetNumberField(TEXT("minBrightness"), Post.AutoExposureMinBrightness);
	Adaptation->SetNumberField(TEXT("maxBrightness"), Post.AutoExposureMaxBrightness);
	Adaptation->SetNumberField(TEXT("bias"), Post.AutoExposureBias);
	Root.SetObjectField(TEXT("adaptation"), Adaptation);
	const float Exposure = View.GetLastEyeAdaptationExposure();
	if (!FMath::IsFinite(Exposure) || Exposure <= 0.0f)
	{
		if (View.State && !GUsingNullRHI)
		{
			Root.SetField(TEXT("ev100"), MakeShared<FJsonValueNull>());
		}
		return;
	}
	Adaptation->SetNumberField(TEXT("exposure"), Exposure);
	// Match UE 5.8's LuminanceMaxFromLensAttenuation. A hard-coded 1.2 assumes
	// legacy 0.65 lens attenuation and biases EV100 on the default 0.78 lens.
	const IConsoleVariable* Extended =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange"));
	const IConsoleVariable* Lens = IConsoleManager::Get().FindConsoleVariable(TEXT("r.EyeAdaptation.LensAttenuation"));
	if (Extended && Lens)
	{
		const float White = Extended->GetInt() == 1 ? 0.78f / FMath::Max(Lens->GetFloat(), 0.01f) : 1.0f;
		Adaptation->SetNumberField(TEXT("luminanceMax"), White);
		Root.SetNumberField(TEXT("ev100"), LuminanceToEV100(White, 1.0f / Exposure));
	}
}

struct FMurimLensProbeResult
{
	bool bLensBlocked = false;
	double NearPlaneHitDistanceCm = 5000.0;
};

FMurimLensProbeResult MeasureCaptureLensOcclusion(const UWorld* World, const AMurimGhostCamera* GhostCamera,
                                                  const AMurimPlayerController* PC)
{
	FMurimLensProbeResult Result;
	if (!World || !World->IsGameWorld())
	{
		return Result;
	}
	FVector EyeLoc = FVector::ZeroVector;
	FRotator EyeRot = FRotator::ZeroRotator;
	if (PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->GetCameraViewPoint(EyeLoc, EyeRot);
	}
	else if (GhostCamera)
	{
		const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
		EyeLoc = FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
		EyeRot = FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0);
	}
	else
	{
		return Result;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimLensOcclusion), false);
	if (GhostCamera)
	{
		Params.AddIgnoredActor(GhostCamera);
	}
	if (PC)
	{
		Params.AddIgnoredActor(PC);
	}

	constexpr double MaxTraceCm = 5000.0;
	constexpr double NearBlockThresholdCm = 35.0; // Matches DEFAULT_NEAR_PLANE_BLOCK_CM in validators.py.

	if (World->OverlapBlockingTestByChannel(EyeLoc, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(8.0f),
	                                        Params))
	{
		Result.bLensBlocked = true;
		Result.NearPlaneHitDistanceCm = 0.0;
		return Result;
	}

	static const FVector2D RayAnglesDeg[5] = {
	    FVector2D(0.0, 0.0), FVector2D(-16.0, 0.0), FVector2D(16.0, 0.0), FVector2D(0.0, -10.0), FVector2D(0.0, 10.0),
	};
	double MinHitDist = MaxTraceCm;
	for (const FVector2D& OffsetDeg : RayAnglesDeg)
	{
		const FRotator RayRot(FMath::Clamp(EyeRot.Pitch + OffsetDeg.Y, -89.0, 89.0), EyeRot.Yaw + OffsetDeg.X, 0.0);
		const FVector EndPt = EyeLoc + RayRot.Vector() * MaxTraceCm;
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, EyeLoc, EndPt, ECC_Visibility, Params))
		{
			MinHitDist = FMath::Min(MinHitDist, static_cast<double>(Hit.Distance));
		}
	}
	Result.NearPlaneHitDistanceCm = MinHitDist;
	Result.bLensBlocked = (MinHitDist < NearBlockThresholdCm);
	return Result;
}

double ComputeP95FromRingSamples(const double* Samples, int32 StoredCount, int32 MaxSamples)
{
	const int32 SampleCount = FMath::Min(StoredCount, MaxSamples);
	if (SampleCount <= 0)
	{
		return 0.0;
	}
	double SortedSamples[4096];
	const int32 Bounded = FMath::Min(SampleCount, 4096);
	for (int32 Idx = 0; Idx < Bounded; ++Idx)
	{
		SortedSamples[Idx] = Samples[Idx];
	}
	Algo::Sort(MakeArrayView(SortedSamples, Bounded));
	const int32 P95Idx = FMath::Clamp(FMath::CeilToInt(0.95 * static_cast<double>(Bounded)) - 1, 0, Bounded - 1);
	return SortedSamples[P95Idx];
}
} // namespace

void UMurimPlaytestHookSubsystem::DestroyCachedOffscreenCaptureActor()
{
	if (IsValid(CachedOffscreenCaptureComp))
	{
		CachedOffscreenCaptureComp->TextureTarget = nullptr;
		CachedOffscreenCaptureComp->UnregisterComponent();
	}
	CachedOffscreenCaptureComp = nullptr;
	if (IsValid(CachedOffscreenCaptureActor))
	{
		CachedOffscreenCaptureActor->Destroy();
	}
	CachedOffscreenCaptureActor = nullptr;
	bHasLastOffscreenCaptureState = false;
}

USceneCaptureComponent2D*
UMurimPlaytestHookSubsystem::EnsureCachedOffscreenCaptureComponent(UWorld* World, UTextureRenderTarget2D* SceneRT)
{
	if (!World || !SceneRT)
	{
		return nullptr;
	}
	if (!IsValid(CachedOffscreenCaptureActor) || !IsValid(CachedOffscreenCaptureComp) ||
	    CachedOffscreenCaptureActor->GetWorld() != World)
	{
		DestroyCachedOffscreenCaptureActor();
		FActorSpawnParameters SpawnParams;
		SpawnParams.ObjectFlags |= RF_Transient;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* CaptureActor =
		    World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		if (!CaptureActor)
		{
			return nullptr;
		}
		USceneCaptureComponent2D* CapComp =
		    NewObject<USceneCaptureComponent2D>(CaptureActor, TEXT("PlaytestOffscreenCapture"));
		if (!CapComp)
		{
			CaptureActor->Destroy();
			return nullptr;
		}
		CapComp->SetFlags(RF_Transient);
		CaptureActor->SetRootComponent(CapComp);
		CapComp->bAlwaysPersistRenderingState = true;
		CapComp->bCaptureEveryFrame = false;
		CapComp->bCaptureOnMovement = false;
		CapComp->PostProcessBlendWeight = 1.0f;
		CapComp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		CapComp->RegisterComponent();
		CachedOffscreenCaptureActor = CaptureActor;
		CachedOffscreenCaptureComp = CapComp;
		bHasLastOffscreenCaptureState = false;
	}
	CachedOffscreenCaptureComp->TextureTarget = SceneRT;
	return CachedOffscreenCaptureComp.Get();
}

namespace
{
void ConfigureOffscreenCaptureFlags(USceneCaptureComponent2D* CapComp, const FMinimalViewInfo& CamView,
                                    bool bLumenGiAllowed, bool bLumenReflAllowed)
{
	CapComp->bAlwaysPersistRenderingState = true;
	CapComp->SetWorldLocationAndRotation(CamView.Location, CamView.Rotation);
	CapComp->FOVAngle = CamView.FOV;
	CapComp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	CapComp->PostProcessBlendWeight = 1.0f;

	CapComp->ShowFlags.EnableAdvancedFeatures();
	CapComp->ShowFlags.SetPostProcessing(true);
	CapComp->ShowFlags.SetPostProcessMaterial(true);
	CapComp->ShowFlags.SetSkyLighting(true);
	CapComp->ShowFlags.SetGlobalIllumination(true);
	CapComp->ShowFlags.SetVolumetricFog(true);
	CapComp->ShowFlags.SetLumenGlobalIllumination(bLumenGiAllowed);
	CapComp->ShowFlags.SetLumenReflections(bLumenReflAllowed);
	if (const int32 SingleLayerWaterIdx = FEngineShowFlags::FindIndexByName(TEXT("SingleLayerWater"));
	    SingleLayerWaterIdx != INDEX_NONE)
	{
		CapComp->ShowFlags.SetSingleFlag(SingleLayerWaterIdx, true);
	}

	CapComp->PostProcessSettings.bOverride_DynamicGlobalIlluminationMethod = true;
	CapComp->PostProcessSettings.DynamicGlobalIlluminationMethod =
	    bLumenGiAllowed ? EDynamicGlobalIlluminationMethod::Lumen : EDynamicGlobalIlluminationMethod::None;
	CapComp->PostProcessSettings.bOverride_ReflectionMethod = true;
	CapComp->PostProcessSettings.ReflectionMethod =
	    bLumenReflAllowed ? EReflectionMethod::Lumen : EReflectionMethod::None;
}

bool ReadOpaqueOffscreenBitmap(UTextureRenderTarget2D* SceneRT, int32 TargetW, int32 TargetH, TArray<FColor>& OutBitmap)
{
	FTextureRenderTargetResource* SceneRes = SceneRT->GameThread_GetRenderTargetResource();
	if (!SceneRes || !SceneRes->ReadPixels(OutBitmap) || OutBitmap.Num() != TargetW * TargetH)
	{
		return false;
	}
	for (FColor& Px : OutBitmap)
	{
		Px.A = 255;
	}
	return true;
}
} // namespace

bool UMurimPlaytestHookSubsystem::RenderSceneViewOffscreen(UWorld* World, UTextureRenderTarget2D* SceneRT,
                                                           const FMinimalViewInfo& CamView, int32 TargetW,
                                                           int32 TargetH, TArray<FColor>& OutBitmap)
{
	USceneCaptureComponent2D* CapComp = EnsureCachedOffscreenCaptureComponent(World, SceneRT);
	if (!CapComp)
	{
		return false;
	}

	const IConsoleVariable* LumenGiVar =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	const IConsoleVariable* LumenReflVar =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.Reflections.Allow"));
	const bool bLumenGiAllowed = !LumenGiVar || LumenGiVar->GetInt() > 0;
	const bool bLumenReflAllowed = !LumenReflVar || LumenReflVar->GetInt() > 0;
	ConfigureOffscreenCaptureFlags(CapComp, CamView, bLumenGiAllowed, bLumenReflAllowed);

	const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather();
	const int32 CurTickInDay = TW ? TW->GetTickInDay() : -1;
	const int32 CurWeather = TW ? static_cast<int32>(TW->GetDisplayWeather()) : -1;
	FPlaytestExtraState& Extra = GetExtraState(this);
	const bool bResolutionChanged = (Extra.LastOffscreenWidth != TargetW || Extra.LastOffscreenHeight != TargetH);
	const bool bPoseChanged = !bHasLastOffscreenCaptureState || bResolutionChanged ||
	                          FVector::DistSquared(LastOffscreenCaptureLoc, CamView.Location) > (50.0 * 50.0) ||
	                          !LastOffscreenCaptureRot.Equals(CamView.Rotation, 2.0f);
	const bool bLightingChanged = (bLastOffscreenLumenGi != bLumenGiAllowed) ||
	                              (bLastOffscreenLumenRefl != bLumenReflAllowed) ||
	                              (LastOffscreenTickInDay != CurTickInDay) || (LastOffscreenWeather != CurWeather);
	Extra.LastOffscreenWidth = TargetW;
	Extra.LastOffscreenHeight = TargetH;

	const bool bAllowWarmup = !bContinuousRecordingActive || ContinuousRecordFrameIndex <= 1;
	const int32 WarmupCaptures = ((bPoseChanged || bLightingChanged) && bAllowWarmup) ? (bLumenGiAllowed ? 12 : 2) : 0;
	for (int32 WarmupIdx = 0; WarmupIdx < WarmupCaptures; ++WarmupIdx)
	{
		CapComp->CaptureScene();
		FlushRenderingCommands();
	}

	CapComp->CaptureScene();
	FlushRenderingCommands();

	bHasLastOffscreenCaptureState = true;
	LastOffscreenCaptureLoc = CamView.Location;
	LastOffscreenCaptureRot = CamView.Rotation;
	bLastOffscreenLumenGi = bLumenGiAllowed;
	bLastOffscreenLumenRefl = bLumenReflAllowed;
	LastOffscreenTickInDay = CurTickInDay;
	LastOffscreenWeather = CurWeather;
	return ReadOpaqueOffscreenBitmap(SceneRT, TargetW, TargetH, OutBitmap);
}

bool UMurimPlaytestHookSubsystem::CaptureSceneAndUiOffscreenToPng(const FString& OutPath, int32 TargetW, int32 TargetH,
                                                                  bool bWriteSidecar)
{
	UWorld* World = GetWorld();
	AMurimPlayerController* PC = ResolvePlayerController();
	if (!World || !PC || !PC->PlayerCameraManager || TargetW <= 0 || TargetH <= 0 || OutPath.IsEmpty())
	{
		return false;
	}

	FMinimalViewInfo CamView;
	PC->PlayerCameraManager->GetCameraViewPoint(CamView.Location, CamView.Rotation);
	CamView.FOV = PC->PlayerCameraManager->GetFOVAngle();

	UTextureRenderTarget2D* SceneRT = EnsureCachedOffscreenSceneRT(TargetW, TargetH);
	UTextureRenderTarget2D* UiRT = EnsureCachedOffscreenUiRT(TargetW, TargetH);
	TArray<FColor> SceneBitmap;
	if (!RenderSceneViewOffscreen(World, SceneRT, CamView, TargetW, TargetH, SceneBitmap))
	{
		return false;
	}
	FPlaytestExtraState& Extra = GetExtraState(this);
	Extra.bCurrentCaptureIsOffscreenUi = true;
	CompositeVisibleUiWidgets(World, UiRT, TargetW, TargetH, SceneBitmap);
	CompositeModalCursorOffscreen(World, UiRT, ResolveGameMode(), Extra, FIntPoint(TargetW, TargetH), SceneBitmap);
	if (!SaveRgbaBitmapAsPng(OutPath, TargetW, TargetH, SceneBitmap))
	{
		Extra.bCurrentCaptureIsOffscreenUi = false;
		return false;
	}
	const bool bSidecarOk = bWriteSidecar ? WriteCaptureMetaSidecar(OutPath, TargetW, TargetH, false) : true;
	Extra.bCurrentCaptureIsOffscreenUi = false;
	return bSidecarOk;
}

namespace
{
// Every door that is not shut, as drawn in this frame. A capture named for an open door can then be checked.
void AppendOpenDoors(FJsonObject& Root, const UWorld* World)
{
	const UMurimDoorRegistrySubsystem* Registry = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	if (!Registry)
	{
		return;
	}
	TArray<TSharedPtr<FJsonValue>> Doors;
	for (const AMurimDoorActor* Door : Registry->GetRegisteredDoors())
	{
		if (!Door || (!Door->GetDoorModel().IsMoving() && Door->GetDoorModel().GetOpenAmount01() <= 0.0))
		{
			continue;
		}
		const TSharedRef<FJsonObject> Entry = MakeShared<FJsonObject>();
		Entry->SetStringField(TEXT("id"), Door->GetDoorId());
		Entry->SetNumberField(TEXT("open"), Door->GetDoorModel().GetOpenAmount01());
		Entry->SetBoolField(TEXT("moving"), Door->GetDoorModel().IsMoving());
		Doors.Add(MakeShared<FJsonValueObject>(Entry));
	}
	Root.SetArrayField(TEXT("openDoors"), Doors);
}

void AppendLampReadings(FJsonObject& Overrides, const UMurimTimeWeatherSubsystem& Weather)
{
	float Paper = 0.0f;
	float Spill = 0.0f;
	if (Weather.ReadLampTestWeights(Paper, Spill))
	{
		Overrides.SetNumberField(TEXT("lampEmissionWeight"), Paper);
		Overrides.SetNumberField(TEXT("lampSpillWeight"), Spill);
	}
	// The southern hall paper lantern is a real bound point light, including when out of frame.
	if (const ULightComponent* Lamp = Weather.FindUrbanLightAt(FVector(8940, -980, 1300)))
	{
		Overrides.SetBoolField(TEXT("hallLampVisible"), Lamp->IsVisible());
		Overrides.SetNumberField(TEXT("hallLampIntensity"), Lamp->Intensity);
	}
}

void AppendSunReadings(FJsonObject& Root, FPlaytestExtraState& Extra, UWorld* World)
{
	if (!World)
	{
		return;
	}
	if (!Extra.Sun.IsValid() || Extra.Sun->GetWorld() != World)
	{
		Extra.Sun.Reset();
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			if (It->ActorHasTag(MurimSceneTags::SunLight))
			{
				Extra.Sun = *It;
				break;
			}
		}
	}
	if (const ADirectionalLight* Sun = Extra.Sun.Get(); Sun && Sun->GetLightComponent())
	{
		// The directional light points along the rays. Both records point toward their source.
		Root.SetArrayField(TEXT("sunRenderedDirection"), DirectionJson(-Sun->GetActorForwardVector()));
		Root.SetNumberField(TEXT("sunRenderedDeg"), -Sun->GetActorRotation().Pitch);
		Root.SetNumberField(TEXT("sunLux"), Sun->GetLightComponent()->Intensity);
	}
}

void AppendEnvironmentReadings(FJsonObject& Root, FJsonObject& Overrides, FPlaytestExtraState& Extra,
                               const UMurimTimeWeatherSubsystem& Weather)
{
	Extra.ObserveWeather(Weather);
	AppendWeatherHistory(Root, Extra);
	if (const UNiagaraComponent* Rain = Weather.GetBoundVfxComponent(MurimSceneTags::RainVfx))
	{
		Overrides.SetBoolField(TEXT("rainHidden"), Rain->bHiddenInGame);
	}
	if (const UNiagaraComponent* Snow = Weather.GetBoundVfxComponent(MurimSceneTags::SnowVfx))
	{
		Overrides.SetBoolField(TEXT("snowHidden"), Snow->bHiddenInGame);
	}
	Root.SetStringField(TEXT("districtName"), Weather.GetCurrentDistrictDisplayName());
	const FMurimWorldEnvironmentSnapshot& Env = Weather.GetEnvironmentSnapshot();
	Root.SetNumberField(TEXT("wetness"), Weather.GetMpcParameterSnapshot().Wetness);
	Root.SetNumberField(TEXT("puddle"), Weather.GetMpcParameterSnapshot().PuddleFill);
	Root.SetNumberField(TEXT("lampWeight"), Weather.GetMpcParameterSnapshot().UrbanLightWeight);
	Root.SetBoolField(TEXT("sheltered"), Weather.IsCameraSheltered());
	Root.SetNumberField(TEXT("sunSimDeg"), FMath::RadiansToDegrees(FMath::Asin(Env.SunDirection.Z)));
	Root.SetArrayField(TEXT("sunSimDirection"),
	                   DirectionJson(FVector(Env.SunDirection.X, Env.SunDirection.Y, Env.SunDirection.Z)));
	AppendLampReadings(Overrides, Weather);
}

void AppendViewportReadings(FJsonObject& Root, FJsonObject& Overrides, UGameInstance* Game, UWorld* World)
{
	ULocalPlayer* const Player = Game ? Game->GetFirstGamePlayer() : nullptr;
	// Do not attribute viewport exposure or show flags to an auxiliary scene capture or a UI texture.
	if (Player && Player->ViewportClient && Player->ViewportClient->Viewport && World)
	{
		const FEngineShowFlags& Flags = Player->ViewportClient->EngineShowFlags;
		Overrides.SetBoolField(TEXT("fog"), Flags.Fog);
		Overrides.SetBoolField(TEXT("bloom"), Flags.Bloom);
		Overrides.SetBoolField(TEXT("directionalLights"), Flags.DirectionalLights);
		Overrides.SetBoolField(TEXT("pointLights"), Flags.PointLights);
		Overrides.SetBoolField(TEXT("spotLights"), Flags.SpotLights);
		FViewport* const Viewport = Player->ViewportClient->Viewport;
		FSceneViewFamilyContext Family(
		    FSceneViewFamily::ConstructionValues(Viewport, World->Scene, Player->ViewportClient->EngineShowFlags));
		FVector EyeLocation;
		FRotator EyeRotation;
		if (const FSceneView* View = Player->CalcSceneView(&Family, EyeLocation, EyeRotation, Viewport))
		{
			AppendExposure(Root, *View);
		}
	}
}
} // namespace

void UMurimPlaytestHookSubsystem::AppendCaptureDimensions(FJsonObject& Root, int32 ExpectedW, int32 ExpectedH,
                                                          bool bAuxiliary) const
{
	FIntPoint ObservedVp(ExpectedW, ExpectedH);
	FIntPoint ObservedBb(ExpectedW, ExpectedH);
	double ScreenPct = 100.0;
	QueryCurrentRenderDimensions(ObservedVp, ObservedBb, ScreenPct);
	if (bAuxiliary)
	{
		ObservedVp = FIntPoint(ExpectedW, ExpectedH);
		ObservedBb = FIntPoint(ExpectedW, ExpectedH);
	}

	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const int32 EffectiveScalabilityLevel = EffectiveGraphicsLevel(Settings);
	const FString PresetStr = Settings ? GraphicsPresetToString(Settings->GetGraphicsQualityPreset()) : TEXT("Unknown");
	Root.SetNumberField(TEXT("expectedWidth"), ExpectedW);
	Root.SetNumberField(TEXT("expectedHeight"), ExpectedH);
	Root.SetNumberField(TEXT("observedViewportWidth"), ObservedVp.X);
	Root.SetNumberField(TEXT("observedViewportHeight"), ObservedVp.Y);
	Root.SetNumberField(TEXT("observedBackbufferWidth"), ObservedBb.X);
	Root.SetNumberField(TEXT("observedBackbufferHeight"), ObservedBb.Y);
	Root.SetNumberField(TEXT("screenPercentageActual"), ScreenPct);
	Root.SetStringField(TEXT("graphicsQualityPreset"), PresetStr);
	Root.SetStringField(TEXT("effectivePreset"), EffectiveGraphicsPresetName(EffectiveScalabilityLevel));
	Root.SetNumberField(TEXT("scalabilityLevel"), EffectiveScalabilityLevel);
	// The city's six Low lighting overrides (UseCitySkyOcclusion) are applied after the scalability groups.
	const auto Occlusion = MakeShared<FJsonObject>();
	for (const TCHAR* Key : {TEXT("r.DistanceFieldAO"), TEXT("r.AOQuality"), TEXT("r.AOSpecularOcclusionMode"),
	                         TEXT("r.AmbientOcclusionLevels"), TEXT("r.Lumen.DiffuseIndirect.Allow"),
	                         TEXT("r.Shadow.Virtual.ResolutionLodBiasLocal"), TEXT("r.LightMaxDrawDistanceScale")})
	{
		if (const IConsoleVariable* Value = IConsoleManager::Get().FindConsoleVariable(Key))
		{
			// GetInt would report a distance scale of 0.7 as 0.
			Occlusion->SetNumberField(Key, Value->IsVariableFloat() ? static_cast<double>(Value->GetFloat())
			                                                          : static_cast<double>(Value->GetInt()));
		}
	}
	Root.SetObjectField(TEXT("occlusion"), Occlusion);
	if (Settings)
	{
		Root.SetNumberField(TEXT("renderScalePct"), Settings->GetRenderScalePct());
	}
	Root.SetStringField(TEXT("activeUpscalerRenderer"), UMurimUserSettings::GetActiveUpscalerRendererName());
}

bool UMurimPlaytestHookSubsystem::WriteCaptureMetaSidecar(const FString& PngPath, int32 ExpectedW, int32 ExpectedH,
                                                          bool bOffscreenUiOnly) const
{
	if (PngPath.IsEmpty())
	{
		return false;
	}
	FString MetaPath = PngPath;
	if (MetaPath.EndsWith(TEXT(".png"), ESearchCase::IgnoreCase))
	{
		MetaPath.LeftChopInline(4);
	}
	MetaPath += TEXT(".meta.json");

	FString MetaJson;
	return BuildCaptureMetaJson(PngPath, ExpectedW, ExpectedH, bOffscreenUiOnly, MetaJson) &&
	       FFileHelper::SaveStringToFile(MetaJson, *MetaPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void UMurimPlaytestHookSubsystem::AppendCaptureOverridesAndExtras(FJsonObject& Root, const FString& CleanPngName,
                                                                  int32 ExpectedW, int32 ExpectedH,
                                                                  bool bOffscreenUiOnly) const
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	const bool bSceneCapture = bOffscreenSceneFallbackForCapture || Extra.bCurrentCaptureIsOffscreenUi;
	if (!Extra.ActiveParityBoard.IsEmpty())
	{
		Root.SetStringField(TEXT("parityBoard"), Extra.ActiveParityBoard);
		if (!Extra.ActiveParityBoardFile.IsEmpty())
		{
			Root.SetStringField(TEXT("boardFile"), Extra.ActiveParityBoardFile);
		}
	}
	const TSharedRef<FJsonObject> Overrides = MakeShared<FJsonObject>();
	Overrides->SetBoolField(TEXT("engineMessages"), GAreScreenMessagesEnabled);
	Overrides->SetBoolField(TEXT("scaleFigure"), !ScaleFigureParts.IsEmpty());
	if (const AActor* Staff = ShadowStaff.Get())
	{
		Overrides->SetNumberField(TEXT("staffLiftCm"), StaffLiftCm);
		Overrides->SetNumberField(TEXT("staffBaseZCm"), Staff->GetActorLocation().Z);
	}
	Overrides->SetBoolField(TEXT("forcedWeather"), Extra.bHasLockedForcedWeather);
	Overrides->SetBoolField(TEXT("precipitationSettled"), Extra.bPrecipitationSettledForPose);
	Root.SetObjectField(TEXT("overrides"), Overrides);
	AppendMaterialAuditFields(Root);
	AppendOpenDoors(Root, GetWorld());
	if (const UMurimTimeWeatherSubsystem* const TW = ResolveTimeWeather())
	{
		AppendEnvironmentReadings(Root, *Overrides, Extra, *TW);
		AppendSunReadings(Root, Extra, GetWorld());
	}
	if (!bOffscreenUiOnly && !bSceneCapture)
	{
		AppendViewportReadings(Root, *Overrides, GetGameInstance(), GetWorld());
	}
	if (CleanPngName.StartsWith(TEXT("_PT-13-st-")))
	{
		if (TSharedPtr<FJsonObject> BoundsObj = BuildPt13WidgetBoundsObject(
		        GetWorld(), Extra, CleanPngName, ExpectedW, ExpectedH, bOffscreenUiOnly || bSceneCapture))
		{
			Root.SetObjectField(TEXT("widgetBounds"), BoundsObj);
		}
	}
}

bool UMurimPlaytestHookSubsystem::BuildCaptureMetaJson(const FString& PngPath, int32 ExpectedW, int32 ExpectedH,
                                                       bool bOffscreenUiOnly, FString& MetaJson) const
{
	FPlaytestExtraState& Extra = GetExtraState(this);
	const bool bSceneCapture = bOffscreenSceneFallbackForCapture || Extra.bCurrentCaptureIsOffscreenUi;
	const bool bOffscreen = FSlateApplication::IsInitialized() && FSlateApplication::Get().IsRenderingOffScreen();
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), PlaytestRunId);
	Root->SetNumberField(TEXT("frameId"), static_cast<double>(GFrameCounter));
	if (bContinuousRecordingActive && ContinuousRecordFrameIndex > 0)
	{
		Root->SetNumberField(TEXT("frameIndex"), ContinuousRecordFrameIndex - 1);
	}
	Root->SetStringField(TEXT("captureMethod"), CaptureMethod(bOffscreenUiOnly, bSceneCapture, bOffscreen));
	if (Extra.Diagnostics)
	{
		Extra.Diagnostics->AppendMetadata(*Root, !bOffscreenUiOnly && !bSceneCapture);
	}
	Root->SetBoolField(TEXT("packaged"), FApp::IsGame() && FPlatformProperties::RequiresCookedData());
	if (bHasForcedSeed)
	{
		// Decimal text preserves all 64 bits through JSON readers using floating point.
		Root->SetStringField(TEXT("seed"), LexToString(ForcedSeed));
	}
	const FString CleanPngName = FPaths::GetCleanFilename(PngPath);
	Root->SetStringField(TEXT("checkId"), ScriptCheckId.IsEmpty() ? TEXT("PT") : ScriptCheckId);
	Root->SetStringField(TEXT("filename"), CleanPngName);
	// ExecuteCurrentStep advances the index before dispatch and waits for the screenshot callback.
	if (!bOffscreenUiOnly && Steps.IsValidIndex(CurrentStepIndex - 1))
	{
		const FMurimPlaytestStep& Step = Steps[CurrentStepIndex - 1];
		if (Step.ResidentId != 0 && FPaths::GetCleanFilename(Step.OutputName) == CleanPngName)
		{
			const TSharedPtr<FJsonObject> State = MurimResidentDev::CaptureState(GetWorld(), Step.ResidentId);
			if (!State)
			{
				return false;
			}
			Root->SetObjectField(TEXT("resident"), State);
			// Bind the sidecar to the exact viewport bytes before the next look can be applied.
			if (!bSceneCapture && PngPath == PendingScreenshotPath && !WorkingPngBytes.IsEmpty())
			{
				const FSHAHash Hash = FSHA1::HashBuffer(WorkingPngBytes.GetData(), WorkingPngBytes.Num());
				Root->SetStringField(TEXT("pngSha1"), Hash.ToString().ToLower());
			}
		}
	}
	AppendCaptureDimensions(*Root, ExpectedW, ExpectedH, bOffscreenUiOnly || bSceneCapture);
	AMurimGameMode* const GM = ResolveGameMode();
	AMurimGhostCamera* const Ghost = ResolveGhostCamera();
	AMurimPlayerController* const PC = ResolvePlayerController();
	AppendViewerPose(*Root, GM, Ghost, PC, Extra);
	AppendSessionAndStreamingMeta(*Root, GM, GetWorld());

	const FMurimLensProbeResult LensProbe = MeasureCaptureLensOcclusion(GetWorld(), Ghost, PC);
	Root->SetBoolField(TEXT("lensBlocked"), LensProbe.bLensBlocked);
	Root->SetNumberField(TEXT("nearPlaneHitDistanceCm"), LensProbe.NearPlaneHitDistanceCm);

	TSharedRef<FJsonObject> ClockObj = MakeShared<FJsonObject>();
	TSharedRef<FJsonObject> WeatherObj = MakeShared<FJsonObject>();
	BuildMetaClockAndWeatherObjects(ResolveTimeWeather(), ClockObj, WeatherObj);
	Root->SetObjectField(TEXT("clock"), ClockObj);
	Root->SetObjectField(TEXT("weather"), WeatherObj);
	AppendCaptureOverridesAndExtras(*Root, CleanPngName, ExpectedW, ExpectedH, bOffscreenUiOnly);

	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&MetaJson);
	return FJsonSerializer::Serialize(Root, Writer);
}

void UMurimPlaytestHookSubsystem::PopulatePerfTimingAverages(const FMurimPerfAccum& InAccum, int32 OverrideRtFrames,
                                                             double OverrideRtSec, FMurimPerfSummary& Out) const
{
	if (InAccum.FrameCount > 0)
	{
		const double Denom = static_cast<double>(InAccum.FrameCount);
		Out.MeanFrameMs = (InAccum.TotalElapsedSec * 1000.0) / Denom;
		Out.MeanGameThreadMs = InAccum.TotalGameThreadMs / Denom;
		const TSharedPtr<FRtCpuTracker, ESPMode::ThreadSafe> Tracker = FindRtTracker(this);
		const int32 EffRtFrames =
		    (OverrideRtFrames >= 0) ? OverrideRtFrames : (Tracker.IsValid() ? Tracker->SampledRtFrames : 0);
		const double EffRtSec =
		    (OverrideRtSec >= 0.0) ? OverrideRtSec : (Tracker.IsValid() ? Tracker->AccumulatedActiveCpuSec : 0.0);
		Out.MeanRenderThreadMs = (GIsThreadedRendering && EffRtFrames > 0)
		                             ? ((EffRtSec * 1000.0) / static_cast<double>(EffRtFrames))
		                             : (InAccum.TotalRenderThreadMs / Denom);
		const double GpuDenom =
		    (InAccum.ValidGpuSampleCount > 0) ? static_cast<double>(InAccum.ValidGpuSampleCount) : Denom;
		Out.MeanGpuMs = InAccum.TotalGpuMs / GpuDenom;
	}
	Out.P95FrameMs =
	    ComputeP95FromRingSamples(InAccum.FrameMsSamples, InAccum.StoredSampleCount, FMurimPerfAccum::MaxPerfSamples);
}

UMurimPlaytestHookSubsystem::FMurimPerfSummary
UMurimPlaytestHookSubsystem::BuildPerfSummaryFromAccum(const FMurimPerfAccum& InAccum, int32 OverrideRtFrames,
                                                       double OverrideRtSec, bool bForActiveWindow) const
{
	FMurimPerfSummary Out;
	Out.FrameCount = InAccum.FrameCount;
	Out.ValidFrameSampleCount = InAccum.ValidFrameSampleCount;
	Out.ValidGpuSampleCount = InAccum.ValidGpuSampleCount;
	Out.PeakFrameMs = InAccum.PeakFrameMs;
	Out.PeakDrawCalls = InAccum.PeakDrawCalls;

	FIntPoint Vp(0, 0);
	FIntPoint Bb(0, 0);
	QueryCurrentRenderDimensions(Vp, Bb, Out.ScreenPercentageActual);
	Out.ViewportWidth = Vp.X;
	Out.ViewportHeight = Vp.Y;
	Out.BackbufferWidth = Bb.X;
	Out.BackbufferHeight = Bb.Y;
	Out.ActiveUpscalerRenderer = UMurimUserSettings::GetActiveUpscalerRendererName();

	const FMurimTextureMemSnapshot CurrentTex = QueryTextureAndRtMemSnapshot();
	Out.AssetVramMiB = CurrentTex.TotalTextureMiB;
	Out.PeakTextureVramMiB = FMath::Max(InAccum.PeakTextureVramMiB, CurrentTex.TotalTextureMiB);
	const double PeakNonStreamingMiB = FMath::Max(InAccum.PeakNonStreamingVramMiB, CurrentTex.NonStreamingMiB);
	const FMurimResidencySnapshot Residency =
	    QueryEngineResidencySnapshot(PeakNonStreamingMiB, InAccum.PeakRenderTargetMiB);
	Out.PeakRenderTargetMiB = FMath::Max(InAccum.PeakRenderTargetMiB, Residency.RenderTargetStatsMiB);
	Out.NaniteStreamingPoolMiB = Residency.NaniteStreamingPoolMiB;
	Out.RvtPoolAllocatedMiB = Residency.RvtPoolAllocatedMiB;
	Out.StaticMeshGeometryMiB = Residency.StaticMeshGeometryMiB;
	Out.ResidencyOverlapExcludedMiB = Residency.ResidencyOverlapExcludedMiB;
	Out.TotalReportedAssetResidencyMiB =
	    FMath::Max(0.0, Out.PeakTextureVramMiB + Out.NaniteStreamingPoolMiB + Out.RvtPoolAllocatedMiB +
		                    Out.StaticMeshGeometryMiB - Out.ResidencyOverlapExcludedMiB);

	PopulatePerfTimingAverages(InAccum, OverrideRtFrames, OverrideRtSec, Out);
	if (const FPlaytestExtraState* Extra = GetExtraStateRegistry().Find(this))
	{
		const FMurimWallPerfAccum* WallAccum =
		    bForActiveWindow ? Extra->ActiveWindowWallAccum.Get() : Extra->PerfWallAccum.Get();
		if (WallAccum)
		{
			Out.Wall = WallAccum->BuildSummary();
		}
	}
	return Out;
}

UMurimPlaytestHookSubsystem::FMurimPerfSummary UMurimPlaytestHookSubsystem::BuildPerfSummary() const
{
	return BuildPerfSummaryFromAccum(PerfAccum);
}

bool UMurimPlaytestHookSubsystem::DispatchEvidenceStep(const FMurimPlaytestStep& Step, AMurimGhostCamera* GhostCamera,
                                                       UMurimTimeWeatherSubsystem* TW)
{
	if (Step.Op == TEXT("follow_route"))
	{
		return HandleFollowRouteStep(Step);
	}
	if (Step.Op == TEXT("probe_subject"))
	{
		return HandleProbeSubjectStep(Step, GhostCamera, TW);
	}
	if (Step.Op == TEXT("record_begin"))
	{
		return HandleRecordBeginStep(Step);
	}
	if (Step.Op == TEXT("record_end"))
	{
		return HandleRecordEndStep(Step, TW);
	}
	if (Step.Op == TEXT("sample_contact"))
	{
		return HandleSampleContactStep(Step, TW);
	}
	if (Step.Op == TEXT("audit_coverage"))
	{
		return HandleAuditCoverageStep(Step, TW);
	}
	if (Step.Op == TEXT("exec_console"))
	{
		return HandleExecConsoleStep(Step);
	}
	return DispatchDiagnosticStep(Step);
}

bool UMurimPlaytestHookSubsystem::HandleExecConsoleStep(const FMurimPlaytestStep& Step)
{
	UWorld* World = GetWorld();
	if (!GEngine || !World)
	{
		RecordAssertionResult(Step.Op, false, TEXT("engine or world unavailable"));
		return true;
	}
	// Exact, case-sensitive allow-list; every command is a literal so script input never reaches the console.
	bool bRan = false;
	if (Step.Target.Equals(TEXT("memreport -full"), ESearchCase::CaseSensitive))
	{
		bRan = GEngine->Exec(World, TEXT("memreport -full"));
	}
	else if (Step.Target.Equals(TEXT("rhi.DumpMemory"), ESearchCase::CaseSensitive))
	{
		bRan = GEngine->Exec(World, TEXT("rhi.DumpMemory"));
	}
	else if (Step.Target.Equals(TEXT("stat streaming"), ESearchCase::CaseSensitive))
	{
		bRan = GEngine->Exec(World, TEXT("stat streaming"));
	}
	else
	{
		UE_LOG(LogMurimGame, Warning, TEXT("exec_console rejected a command outside the diagnostic allow-list."));
		RecordAssertionResult(Step.Op, false, TEXT("command not allow-listed"));
		return true;
	}
	RecordAssertionResult(Step.Op + TEXT(" ") + Step.Target, bRan, bRan ? TEXT("ok") : TEXT("console command failed"));
	return true;
}

namespace
{
bool IsValidMeasureAirBasename(const FString& OutputName)
{
	FString Stem = OutputName;
	return Stem.RemoveFromEnd(TEXT(".json"), ESearchCase::CaseSensitive) && !Stem.IsEmpty() &&
	       FPaths::ValidatePath(Stem) &&
	       Algo::AllOf(Stem, [](TCHAR C) { return FChar::IsAlnum(C) || C == TEXT('_') || C == TEXT('-'); });
}
} // namespace

bool UMurimPlaytestHookSubsystem::HandleMeasureAirStep(const FMurimPlaytestStep& Step)
{
	UWorld* const World = GetWorld();
	const auto* TW = ResolveTimeWeather();
	const bool bSettledCity = TW && TW->IsShuangjinCityWorld() && TW->IsPaused() && !TW->GetWeatherModel().IsBlending();
	if (!World || !bHasForcedSeed || !bSettledCity || !IsValidMeasureAirBasename(Step.OutputName))
	{
		RecordAssertionResult(Step.Op, false, TEXT("requires a JSON basename, seed and paused, settled Shuangjin"));
		return true;
	}
	auto Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), PlaytestRunId);
	Root->SetStringField(TEXT("checkId"), ScriptCheckId.IsEmpty() ? TEXT("PT") : ScriptCheckId);
	Root->SetNumberField(TEXT("frameId"), static_cast<double>(GFrameCounter));
	Root->SetStringField(TEXT("seed"), LexToString(ForcedSeed));
	const int32 Level = EffectiveGraphicsLevel(UMurimUserSettings::Get());
	Root->SetStringField(TEXT("effectivePreset"), EffectiveGraphicsPresetName(Level));
	Root->SetNumberField(TEXT("scalabilityLevel"), Level);
	auto Clock = MakeShared<FJsonObject>();
	auto Weather = MakeShared<FJsonObject>();
	BuildMetaClockAndWeatherObjects(TW, Clock, Weather);
	Root->SetObjectField(TEXT("clock"), Clock);
	Root->SetObjectField(TEXT("weather"), Weather);
	FString Detail;
	if (!MurimAtmosphereProbe::Measure(*World, *Root, Detail))
	{
		RecordAssertionResult(Step.Op, false, Detail);
		return true;
	}
	FString Json;
	const bool bSaved = FJsonSerializer::Serialize(Root, TJsonWriterFactory<>::Create(&Json)) &&
	                    WriteSanitizedJsonArtifact(Step.OutputName, Json);
	RecordAssertionResult(Step.Op, bSaved, bSaved ? TEXT("ok") : TEXT("failed to write air measurements"));
	return true;
}

/** Hold the cast's faces or detail levels, or change the look of a single standing actor. */
bool UMurimPlaytestHookSubsystem::HandleResidentStep(const FMurimPlaytestStep& Step)
{
	FramesSinceVisualOverride = 0;
	if (Step.Op == TEXT("resident_look") && Step.LookId == INDEX_NONE)
	{
		RecordAssertionResult(Step.Op, false, TEXT("lookId must be an integer from 1 to 310"));
		return true;
	}
	if (Step.Op == TEXT("resident_lod") && !Step.bHasSpeed)
	{
		RecordAssertionResult(Step.Op, false, TEXT("speed is missing, -1 to 2"));
		return true;
	}
	FString Absent;
	if (!MurimResidentDev::HasWholeCast(GetWorld(), Absent))
	{
		RecordAssertionResult(Step.Op, false, TEXT("not everybody stands: ") + Absent);
		return true;
	}
	if (Step.Op == TEXT("resident_look"))
	{
		const int32 Model = MurimResidentDev::SetLook(GetWorld(), Step.LookId);
		RecordAssertionResult(Step.Op, Model != INDEX_NONE,
		                      FString::Printf(TEXT("look %d on resident %d"), Step.LookId, Model));
		return true;
	}
	// The level of the frame before, so that a run can be checked against the distance it was taken from
	const FString Nearest = MurimResidentDev::DescribeNearest(GetWorld());
	UE_LOG(LogMurimGame, Log, TEXT("[Residents] %s before %s"), *Nearest, *Step.Op);
	const MurimResidentDev::FFace Face =
	    Step.bFlag ? MurimResidentDev::FFace{true, Step.X, Step.YawDeg, Step.PitchDeg} : MurimResidentDev::FFace{};
	const bool bTook =
	    Step.Op == TEXT("resident_face") ? MurimResidentDev::SetFace(Face) : MurimResidentDev::SetForcedLod(Step.Speed);
	RecordAssertionResult(Step.Op, bTook, bTook ? *Nearest : TEXT("the switch did not take the value"));
	return true;
}

bool UMurimPlaytestHookSubsystem::DispatchDiagnosticStep(const FMurimPlaytestStep& Step)
{
	UWorld* const World = GetWorld();
	if (!World || !GEngine)
	{
		return false;
	}
	if (Step.Op == TEXT("measure_air"))
	{
		return HandleMeasureAirStep(Step);
	}
	if (Step.Op == TEXT("show_layer"))
	{
		const bool bKnown = ShowDiagnosticLayer(Step.Target, Step.bFlag);
		if (bKnown)
		{
			bDiagnosticLayersAltered = true;
		}
		RecordAssertionResult(TEXT("show_layer ") + Step.Target, bKnown,
		                      bKnown ? TEXT("ok") : TEXT("unknown or missing layer"));
		FramesSinceVisualOverride = 0;
		return bKnown;
	}
	if (Step.Op == TEXT("scale_figure"))
	{
		const bool bPlaced = PlaceScaleFigure(Step);
		RecordAssertionResult(Step.Op, bPlaced, bPlaced ? TEXT("ok") : TEXT("figure could not be placed"));
		return bPlaced;
	}
	if (Step.Op == TEXT("resident_face") || Step.Op == TEXT("resident_lod") || Step.Op == TEXT("resident_look"))
	{
		return HandleResidentStep(Step);
	}
	if (Step.Op == TEXT("shadow_staff"))
	{
		const bool bPlaced = PlaceShadowStaff(Step);
		RecordAssertionResult(Step.Op, bPlaced, bPlaced ? TEXT("ok") : TEXT("invalid lift, receiver or mesh"));
		return bPlaced;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::PlaceShadowStaff(const FMurimPlaytestStep& Step)
{
	// The same loose staff as the training room. Its asset origin lies on the underside.
	if (AActor* Previous = ShadowStaff.Get())
	{
		Previous->Destroy();
	}
	ShadowStaff.Reset();
	FramesSinceVisualOverride = 0;
	if (!Step.bFlag)
	{
		return true;
	}
	if (Step.Speed != 0 && Step.Speed != 10 && Step.Speed != 100)
	{
		return false;
	}
	UWorld* World = GetWorld();
	const FVector Foot(Step.X, Step.Y, Step.Z);
	const FVector Up(0.0, 0.0, 20.0);
	FHitResult Ground;
	if (!World || !World->LineTraceSingleByChannel(Ground, Foot + Up, Foot - Up, ECC_Visibility) ||
	    Ground.ImpactNormal.Z < 0.99)
	{
		return false;
	}
	UStaticMesh* StaffMesh =
	    LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Shuangjin/Meshes/Furniture/SM_Staff_On_Floor.SM_Staff_On_Floor"));
	AStaticMeshActor* Staff = StaffMesh ? World->SpawnActor<AStaticMeshActor>() : nullptr;
	if (!Staff)
	{
		return false;
	}
	StaffLiftCm = Step.Speed;
	UStaticMeshComponent* Mesh = Staff->GetStaticMeshComponent();
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetStaticMesh(StaffMesh);
	Mesh->SetCastShadow(true);
	Staff->SetActorLocationAndRotation(Ground.ImpactPoint + FVector(0.0, 0.0, StaffLiftCm),
	                                   FRotator(0.0, Step.YawDeg, 0.0));
	ShadowStaff = Staff;
	return true;
}

namespace
{
bool ApplyLampDiagnosticLayer(UMurimTimeWeatherSubsystem* Weather, const FString& Layer, bool bShow)
{
	if (!Weather)
	{
		return false;
	}
	// One cause at a time. Reset to the schedule on restoration, including after a time change.
	TOptional<float> Emission, Spill;
	if (Layer == TEXT("force_lamps") && bShow)
	{
		Emission = 1.0f;
		Spill = 1.0f;
	}
	else if (Layer == TEXT("lamp_emission") && !bShow)
	{
		Emission = 0.0f;
	}
	else if (Layer == TEXT("lamp_spill") && !bShow)
	{
		Spill = 0.0f;
	}
	Weather->SetLampTestWeights(Emission, Spill);
	return true;
}

bool ApplyWeatherSpritesLayer(const UMurimTimeWeatherSubsystem* Weather, bool bShow)
{
	// Wetness, puddles and light stay as they are. Without a sprite system there is nothing to hide.
	bool bFound = false;
	if (!Weather)
	{
		return false;
	}
	for (const FName& Tag : {MurimSceneTags::RainVfx, MurimSceneTags::SnowVfx})
	{
		if (UNiagaraComponent* const Sprites = Weather->GetBoundVfxComponent(Tag))
		{
			Sprites->SetHiddenInGame(!bShow);
			bFound = true;
		}
	}
	return bFound;
}
} // namespace

bool UMurimPlaytestHookSubsystem::ShowDiagnosticLayer(const FString& Layer, bool bShow)
{
	// A closed list. Scripts name a layer of the picture and never carry engine commands.
	UGameViewportClient* const Viewport = GEngine ? GEngine->GameViewport : nullptr;
	if (!Viewport)
	{
		return false;
	}
	if (Layer == TEXT("fog"))
	{
		Viewport->EngineShowFlags.SetFog(bShow);
		return true;
	}
	if (Layer == TEXT("sun_and_moon"))
	{
		Viewport->EngineShowFlags.SetDirectionalLights(bShow);
		return true;
	}
	if (Layer == TEXT("bloom"))
	{
		Viewport->EngineShowFlags.SetBloom(bShow);
		return true;
	}
	if (Layer == TEXT("urban_lights"))
	{
		Viewport->EngineShowFlags.SetPointLights(bShow);
		Viewport->EngineShowFlags.SetSpotLights(bShow);
		return true;
	}
	if (Layer == TEXT("lamp_emission") || Layer == TEXT("lamp_spill") || Layer == TEXT("force_lamps"))
	{
		return ApplyLampDiagnosticLayer(ResolveTimeWeather(), Layer, bShow);
	}
	if (Layer == TEXT("engine_messages"))
	{
		if (!bEngineMessagesAltered)
		{
			bSavedEngineMessagesEnabled = GAreScreenMessagesEnabled;
			bEngineMessagesAltered = true;
		}
		GAreScreenMessagesEnabled = bShow;
		return true;
	}
	if (Layer == TEXT("weather_sprites"))
	{
		return ApplyWeatherSpritesLayer(ResolveTimeWeather(), bShow);
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::PlaceScaleFigure(const FMurimPlaytestStep& Step)
{
	// A dark 1.75 m stand-in for reading size and silhouette. It lives in the running game only, never in a map.
	struct FPart
	{
		const TCHAR* Shape;
		FVector CenterCm;
		FVector Scale;
	};
	static const FPart Parts[] = {
	    {TEXT("/Engine/BasicShapes/Cone.Cone"), FVector(0.0, 0.0, 84.0), FVector(0.50, 0.60, 1.68)},
	    {TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), FVector(0.0, 0.0, 113.0), FVector(0.24, 0.38, 0.52)},
	    {TEXT("/Engine/BasicShapes/Sphere.Sphere"), FVector(0.0, 0.0, 138.0), FVector(0.25, 0.46, 0.22)},
	    {TEXT("/Engine/BasicShapes/Sphere.Sphere"), FVector(0.0, 0.0, 162.5), FVector(0.19, 0.17, 0.25)},
	};
	UWorld* const World = GetWorld();
	for (const TWeakObjectPtr<AActor>& Old : ScaleFigureParts)
	{
		if (AActor* const Part = Old.Get())
		{
			Part->Destroy();
		}
	}
	ScaleFigureParts.Reset();
	FramesSinceVisualOverride = 0;
	if (!Step.bFlag)
	{
		return true;
	}
	constexpr double GroundSearchUpCm = 60.0;
	constexpr double GroundSearchDownCm = 500.0;
	FVector FootCm(Step.X, Step.Y, Step.Z);
	FHitResult Ground;
	if (World->LineTraceSingleByChannel(Ground, FootCm + FVector(0.0, 0.0, GroundSearchUpCm),
	                                    FootCm - FVector(0.0, 0.0, GroundSearchDownCm), ECC_Visibility))
	{
		FootCm = Ground.ImpactPoint;
	}
	const FTransform Base(FRotator(0.0, Step.YawDeg, 0.0), FootCm);
	UMaterialInterface* const Cloth =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Shuangjin/Materials/MI_Cloth_Indigo.MI_Cloth_Indigo"));
	for (const FPart& Part : Parts)
	{
		AStaticMeshActor* const Actor = World->SpawnActor<AStaticMeshActor>();
		UStaticMesh* const Shape = LoadObject<UStaticMesh>(nullptr, Part.Shape);
		if (!Actor || !Shape)
		{
			return false;
		}
		UStaticMeshComponent* const Mesh = Actor->GetStaticMeshComponent();
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetStaticMesh(Shape);
		Mesh->SetMaterial(0, Cloth);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Actor->SetActorTransform(FTransform(FQuat::Identity, Part.CenterCm, Part.Scale) * Base);
		ScaleFigureParts.Add(Actor);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleFollowRouteStep(const FMurimPlaytestStep& Step)
{
	ActiveRouteWaypointsCm = Step.WaypointsCm;
	ActiveRouteId = Step.RouteId.IsEmpty() ? Step.Target : Step.RouteId;
	ActiveRouteOutputName = Step.OutputName;
	ActiveRouteWaypointIndex = 0;
	ActiveRouteFrameCount = 0;
	ActiveRouteMaxFrames = FMath::Clamp(Step.MaxFrames > 0 ? Step.MaxFrames : 3600, 1, 14400);
	ActiveRouteSpeedCmPerSec =
	    FMath::Clamp(Step.StepSpeedCmPerSec > 0.0 ? Step.StepSpeedCmPerSec : 600.0, 150.0, 1800.0);
	bActiveRouteKeepsFacing = Step.bFlag;
	ActiveRouteTrace.Reset();
	if (ActiveRouteWaypointsCm.IsEmpty())
	{
		RecordAssertionResult(ActiveRouteId, false, TEXT("follow_route has zero waypoints"));
		return true;
	}
	bRouteFollowingActive = true;
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleProbeSubjectStep(const FMurimPlaytestStep& Step,
                                                         const AMurimGhostCamera* GhostCamera,
                                                         const UMurimTimeWeatherSubsystem* TW)
{
	const FString Subject = Step.SubjectId.IsEmpty() ? Step.Target : Step.SubjectId;
	const FVector TargetPt(Step.X, Step.Y, Step.Z);
	FVector EyePt = TargetPt + FVector(-200.0, 0.0, 170.0);
	if (GhostCamera)
	{
		const FMurimVec3& Pos = GhostCamera->GetPose().PositionCm;
		EyePt = FVector(Pos.X, Pos.Y, Pos.Z);
	}
	static const FVector AnchorOffsets[4] = {
	    FVector(0.0, 0.0, 0.0),
	    FVector(0.0, 0.0, 80.0),
	    FVector(35.0, 0.0, 40.0),
	    FVector(-35.0, 0.0, 40.0),
	};
	int32 ClearAnchors = 0;
	if (const UWorld* World = GetWorld())
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimProbeSubject), true);
		if (GhostCamera)
		{
			Params.AddIgnoredActor(GhostCamera);
		}
		for (const FVector& Offset : AnchorOffsets)
		{
			FHitResult Hit;
			const FVector Anchor = TargetPt + Offset;
			const bool bBlocked = World->LineTraceSingleByChannel(Hit, EyePt, Anchor, ECC_Visibility, Params);
			if (!bBlocked || FVector::Dist(Hit.ImpactPoint, Anchor) <= 35.0)
			{
				++ClearAnchors;
			}
		}
	}
	else
	{
		ClearAnchors = 4;
	}
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FString SettingsPresetStr =
	    Settings ? GraphicsPresetToString(Settings->GetGraphicsQualityPreset()) : TEXT("High");
	const FString EffectivePresetStr = EffectiveGraphicsPresetName(EffectiveGraphicsLevel(Settings));
	const FPlaytestExtraState& Extra = GetExtraState(this);
	const FString RequestedPresetStr =
	    !Step.RequestedPreset.IsEmpty()
	        ? Step.RequestedPreset
	        : (!Extra.LastRequestedGraphicsPreset.IsEmpty() ? Extra.LastRequestedGraphicsPreset : SettingsPresetStr);

	FMurimCoverageAuditEntry Entry;
	Entry.Key = Step.OutputName.IsEmpty() ? Subject : FPaths::GetBaseFilename(Step.OutputName);
	Entry.SubjectId = Subject;
	Entry.District = TW ? TW->GetCurrentDistrictDisplayName() : TEXT("Unknown");
	Entry.RequestedPreset = RequestedPresetStr;
	Entry.EffectivePreset = EffectivePresetStr;
	Entry.VisibleAnchorFraction = static_cast<double>(ClearAnchors) / 4.0;
	Entry.DistanceCm = FVector::Dist(EyePt, TargetPt);
	Entry.bObstructed = (ClearAnchors < 3);
	RecordedCoverageEntries.Add(Entry);
	if (!Step.OutputName.IsEmpty())
	{
		FIntPoint Vp(ExpectedCaptureWidth, ExpectedCaptureHeight);
		FIntPoint Bb(ExpectedCaptureWidth, ExpectedCaptureHeight);
		double ScreenPct = 100.0;
		QueryCurrentRenderDimensions(Vp, Bb, ScreenPct);
		TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
		Obj->SetNumberField(TEXT("schemaVersion"), 1);
		Obj->SetStringField(TEXT("runId"), PlaytestRunId);
		Obj->SetStringField(TEXT("subjectId"), Entry.SubjectId);
		Obj->SetStringField(TEXT("ownerId"), Entry.SubjectId);
		Obj->SetStringField(TEXT("district"), Entry.District);
		Obj->SetStringField(TEXT("qualityPreset"), Entry.EffectivePreset);
		Obj->SetStringField(TEXT("requestedPreset"), Entry.RequestedPreset);
		Obj->SetStringField(TEXT("effectivePreset"), Entry.EffectivePreset);
		Obj->SetNumberField(TEXT("viewportWidth"), Vp.X);
		Obj->SetNumberField(TEXT("viewportHeight"), Vp.Y);
		Obj->SetNumberField(TEXT("backbufferWidth"), Bb.X);
		Obj->SetNumberField(TEXT("backbufferHeight"), Bb.Y);
		Obj->SetObjectField(TEXT("pose"), BuildMetaCameraPoseObject(GhostCamera, ResolvePlayerController()));
		TSharedRef<FJsonObject> ClockObj = MakeShared<FJsonObject>();
		TSharedRef<FJsonObject> WeatherObj = MakeShared<FJsonObject>();
		BuildMetaClockAndWeatherObjects(TW, ClockObj, WeatherObj);
		Obj->SetObjectField(TEXT("clock"), ClockObj);
		Obj->SetObjectField(TEXT("weather"), WeatherObj);
		Obj->SetNumberField(TEXT("visibleAnchorFraction"), Entry.VisibleAnchorFraction);
		Obj->SetNumberField(TEXT("distanceCm"), Entry.DistanceCm);
		Obj->SetBoolField(TEXT("obstructed"), Entry.bObstructed);
		FString OutJson;
		const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
		FJsonSerializer::Serialize(Obj, Writer);
		WriteSanitizedJsonArtifact(Step.OutputName, OutJson);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleRecordBeginStep(const FMurimPlaytestStep& Step)
{
	FinishMotionPngQueue(false);
	const TCHAR* Cmd = FCommandLine::Get();
	if (FParse::Param(Cmd, TEXT("PlaytestFrameMetadata")) && FParse::Param(Cmd, TEXT("PlaytestAsyncPng")))
	{
		GetExtraState(this).MotionPng = MakeUnique<FMurimMotionPngQueue>();
	}
	const FString RawStem =
	    !Step.ClipStem.IsEmpty() ? Step.ClipStem : (!Step.OutputName.IsEmpty() ? Step.OutputName : Step.Target);
	ContinuousRecordStem = FPaths::GetBaseFilename(FPaths::GetCleanFilename(RawStem));
	if (ContinuousRecordStem.IsEmpty())
	{
		ContinuousRecordStem = TEXT("clip_unnamed");
	}
	ContinuousRecordFps = FMath::Clamp(Step.RecordFps > 0 ? Step.RecordFps : 60, 15, 120);
	ContinuousRecordMaxFrames = FMath::Clamp(Step.MaxFrames > 0 ? Step.MaxFrames : 1800, 1, 7200);
	ContinuousRecordFrameIndex = 0;
	ContinuousRecordedFrames.Reset();
	ContinuousRecordDir =
	    FPaths::Combine(FPaths::ProjectSavedDir(), PlaytestOutDirRel, ContinuousRecordStem + TEXT("_frames"));
	IFileManager::Get().MakeDirectory(*ContinuousRecordDir, true);
	bContinuousRecordingActive = true;
	return true;
}

FString UMurimPlaytestHookSubsystem::AppendArtifactContextMetadata(FJsonObject& Root,
                                                                   const UMurimTimeWeatherSubsystem* TW) const
{
	if (TW)
	{
		Root.SetStringField(TEXT("district"), TW->GetCurrentDistrictDisplayName());
		TSharedRef<FJsonObject> ClockObj = MakeShared<FJsonObject>();
		TSharedRef<FJsonObject> WeatherObj = MakeShared<FJsonObject>();
		BuildMetaClockAndWeatherObjects(TW, ClockObj, WeatherObj);
		Root.SetObjectField(TEXT("clock"), ClockObj);
		Root.SetObjectField(TEXT("weather"), WeatherObj);
	}
	FIntPoint Vp(ExpectedCaptureWidth, ExpectedCaptureHeight);
	FIntPoint Bb(ExpectedCaptureWidth, ExpectedCaptureHeight);
	double ScreenPct = 100.0;
	QueryCurrentRenderDimensions(Vp, Bb, ScreenPct);
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FString PresetStr = Settings ? GraphicsPresetToString(Settings->GetGraphicsQualityPreset()) : TEXT("High");
	Root.SetStringField(TEXT("qualityPreset"), PresetStr);
	Root.SetNumberField(TEXT("viewportWidth"), Vp.X);
	Root.SetNumberField(TEXT("viewportHeight"), Vp.Y);
	Root.SetNumberField(TEXT("backbufferWidth"), Bb.X);
	Root.SetNumberField(TEXT("backbufferHeight"), Bb.Y);
	return PresetStr;
}

bool UMurimPlaytestHookSubsystem::FinishMotionPngQueue(bool bRecordEnd)
{
	auto& Queue = GetExtraState(this).MotionPng;
	if (!Queue)
	{
		return true;
	}
	const FString Error = Queue->Finish(ContinuousRecordFrameIndex, bRecordEnd);
	Queue.Reset();
	if (!Error.IsEmpty())
	{
		RecordAssertionResult(TEXT("motion PNG"), false, Error);
		UE_LOG(LogMurimGame, Error, TEXT("Motion recording failed: %s"), *Error);
		return false;
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleRecordEndStep(const FMurimPlaytestStep& Step,
                                                      const UMurimTimeWeatherSubsystem* TW)
{
	bContinuousRecordingActive = false;
	if (!FinishMotionPngQueue(true))
	{
		return true; // No clip receipt for a partial or failed sequence.
	}
	const FString OutName = Step.OutputName.IsEmpty() ? (ContinuousRecordStem + TEXT(".clip.json"))
	                                                  : FPaths::GetCleanFilename(Step.OutputName);
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), PlaytestRunId);
	Root->SetStringField(TEXT("clipStem"), ContinuousRecordStem);
	Root->SetNumberField(TEXT("fps"), ContinuousRecordFps);
	Root->SetNumberField(TEXT("frameCount"), ContinuousRecordedFrames.Num());
	if (TW)
	{
		Root->SetNumberField(TEXT("endTickInDay"), TW->GetTickInDay());
	}
	AppendArtifactContextMetadata(*Root, TW);
	Root->SetObjectField(TEXT("pose"), BuildMetaCameraPoseObject(ResolveGhostCamera(), ResolvePlayerController()));
	TArray<TSharedPtr<FJsonValue>> FrameArr;
	FrameArr.Reserve(ContinuousRecordedFrames.Num());
	for (const FMurimRecordedClipFrame& Fr : ContinuousRecordedFrames)
	{
		TSharedRef<FJsonObject> FObj = MakeShared<FJsonObject>();
		FObj->SetNumberField(TEXT("frameIndex"), Fr.FrameIndex);
		FObj->SetNumberField(TEXT("ptsSec"), Fr.PtsSec);
		FObj->SetNumberField(TEXT("tickInDay"), Fr.TickInDay);
		FObj->SetBoolField(TEXT("paused"), Fr.bPaused);
		FrameArr.Add(MakeShared<FJsonValueObject>(FObj));
	}
	Root->SetArrayField(TEXT("frames"), FrameArr);
	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	if (!FJsonSerializer::Serialize(Root, Writer) || !WriteSanitizedJsonArtifact(OutName, OutJson))
	{
		RecordAssertionResult(OutName, false, TEXT("clip receipt write failed"));
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleSampleContactStep(const FMurimPlaytestStep& Step,
                                                          const UMurimTimeWeatherSubsystem* TW)
{
	const FString Subject = Step.SubjectId.IsEmpty() ? Step.Target : Step.SubjectId;
	const FVector ProbePt(Step.X, Step.Y, Step.Z);
	bool bHit = false;
	FVector ImpactPt = ProbePt;
	FVector ImpactNormal = FVector::UpVector;
	const AMurimGhostCamera* GhostCamera = ResolveGhostCamera();
	FVector EyePt = ProbePt + FVector(-200.0, 0.0, 170.0);
	if (GhostCamera)
	{
		const FMurimVec3& Pos = GhostCamera->GetPose().PositionCm;
		EyePt = FVector(Pos.X, Pos.Y, Pos.Z);
	}
	int32 ClearAnchors = 0;
	if (const UWorld* World = GetWorld())
	{
		FHitResult Hit;
		const FVector Start = ProbePt + FVector(0.0, 0.0, 200.0);
		const FVector End = ProbePt - FVector(0.0, 0.0, 400.0);
		bHit = World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility);
		if (bHit)
		{
			ImpactPt = Hit.ImpactPoint;
			ImpactNormal = Hit.ImpactNormal;
		}

		FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimSampleContactAudit), true);
		if (GhostCamera)
		{
			Params.AddIgnoredActor(GhostCamera);
		}
		static const FVector AnchorOffsets[4] = {
		    FVector(0.0, 0.0, 40.0),
		    FVector(0.0, 0.0, 100.0),
		    FVector(50.0, 0.0, 60.0),
		    FVector(-50.0, 0.0, 60.0),
		};
		for (const FVector& Offset : AnchorOffsets)
		{
			FHitResult LosHit;
			const FVector Anchor = ProbePt + Offset;
			const bool bBlocked = World->LineTraceSingleByChannel(LosHit, EyePt, Anchor, ECC_Visibility, Params);
			if (!bBlocked || FVector::Dist(LosHit.ImpactPoint, Anchor) <= 50.0)
			{
				++ClearAnchors;
			}
		}
	}
	else
	{
		ClearAnchors = 4;
	}
	const UMurimUserSettings* ContactSettings = UMurimUserSettings::Get();
	const FString ContactSettingsPreset =
	    ContactSettings ? GraphicsPresetToString(ContactSettings->GetGraphicsQualityPreset()) : TEXT("High");
	const FString ContactEffectivePreset = EffectiveGraphicsPresetName(EffectiveGraphicsLevel(ContactSettings));
	const FPlaytestExtraState& ContactExtra = GetExtraState(this);
	const FString ContactRequestedPreset =
	    !Step.RequestedPreset.IsEmpty()
	        ? Step.RequestedPreset
	        : (!ContactExtra.LastRequestedGraphicsPreset.IsEmpty() ? ContactExtra.LastRequestedGraphicsPreset
	                                                               : ContactSettingsPreset);

	FMurimCoverageAuditEntry Entry;
	Entry.Key = !Subject.IsEmpty() ? Subject
	                               : (!Step.OutputName.IsEmpty()
	                                      ? FPaths::GetBaseFilename(Step.OutputName)
	                                      : FString::Printf(TEXT("BRTH_%03d"), RecordedCoverageEntries.Num() + 1));
	Entry.SubjectId = Subject.IsEmpty() ? Entry.Key : Subject;
	Entry.District = TW ? TW->GetCurrentDistrictDisplayName() : TEXT("Unknown");
	Entry.RequestedPreset = ContactRequestedPreset;
	Entry.EffectivePreset = ContactEffectivePreset;
	Entry.VisibleAnchorFraction = static_cast<double>(ClearAnchors) / 4.0;
	Entry.DistanceCm = FVector::Dist(EyePt, ProbePt);
	Entry.bObstructed = (ClearAnchors < 3);
	RecordedCoverageEntries.Add(Entry);
	if (!Step.OutputName.IsEmpty())
	{
		TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
		Root->SetNumberField(TEXT("schemaVersion"), 1);
		Root->SetStringField(TEXT("runId"), PlaytestRunId);
		Root->SetStringField(TEXT("subjectId"), Entry.SubjectId);
		Root->SetBoolField(TEXT("hasContact"), bHit);
		Root->SetNumberField(TEXT("probeZCm"), ProbePt.Z);
		Root->SetNumberField(TEXT("contactZCm"), ImpactPt.Z);
		Root->SetNumberField(TEXT("verticalDeltaCm"), FMath::Abs(ImpactPt.Z - ProbePt.Z));
		Root->SetNumberField(TEXT("normalZ"), ImpactNormal.Z);
		if (TW)
		{
			Root->SetNumberField(TEXT("tickInDay"), TW->GetTickInDay());
		}
		FString OutJson;
		const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
		FJsonSerializer::Serialize(Root, Writer);
		WriteSanitizedJsonArtifact(Step.OutputName, OutJson);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::HandleAuditCoverageStep(const FMurimPlaytestStep& Step,
                                                          const UMurimTimeWeatherSubsystem* TW)
{
	const FString OutName =
	    Step.OutputName.IsEmpty() ? TEXT("coverage.json") : FPaths::GetCleanFilename(Step.OutputName);
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), PlaytestRunId);
	Root->SetStringField(TEXT("checkId"), ScriptCheckId);
	Root->SetNumberField(TEXT("entryCount"), RecordedCoverageEntries.Num());
	const FString PresetStr = AppendArtifactContextMetadata(*Root, TW);
	TArray<TSharedPtr<FJsonValue>> Arr;
	Arr.Reserve(RecordedCoverageEntries.Num());
	for (const FMurimCoverageAuditEntry& E : RecordedCoverageEntries)
	{
		const FString EntryEffective = E.EffectivePreset.IsEmpty() ? PresetStr : E.EffectivePreset;
		const FString EntryRequested = E.RequestedPreset.IsEmpty() ? EntryEffective : E.RequestedPreset;
		TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
		Obj->SetStringField(TEXT("key"), E.Key);
		Obj->SetStringField(TEXT("subjectId"), E.SubjectId);
		Obj->SetStringField(TEXT("ownerId"), E.SubjectId);
		Obj->SetStringField(TEXT("district"), E.District);
		Obj->SetStringField(TEXT("qualityPreset"), EntryEffective);
		Obj->SetStringField(TEXT("requestedPreset"), EntryRequested);
		Obj->SetStringField(TEXT("effectivePreset"), EntryEffective);
		Obj->SetNumberField(TEXT("visibleAnchorFraction"), E.VisibleAnchorFraction);
		Obj->SetNumberField(TEXT("distanceCm"), E.DistanceCm);
		Obj->SetBoolField(TEXT("obstructed"), E.bObstructed);
		Arr.Add(MakeShared<FJsonValueObject>(Obj));
	}
	Root->SetArrayField(TEXT("records"), Arr);
	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	WriteSanitizedJsonArtifact(OutName, OutJson);
	return true;
}

void UMurimPlaytestHookSubsystem::FlushActiveRouteTraceArtifact(bool bCompleted) const
{
	if (ActiveRouteOutputName.IsEmpty())
	{
		return;
	}
	const double FinalDispCm = (ActiveRouteTrace.Num() >= 2)
	                               ? FVector::Dist(ActiveRouteTrace[0].PositionCm, ActiveRouteTrace.Last().PositionCm)
	                               : 0.0;
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), PlaytestRunId);
	Root->SetStringField(TEXT("routeId"), ActiveRouteId);
	Root->SetBoolField(TEXT("completed"), bCompleted);
	Root->SetNumberField(TEXT("sampleCount"), ActiveRouteTrace.Num());
	Root->SetNumberField(TEXT("finalDisplacementCm"), FinalDispCm);
	TArray<TSharedPtr<FJsonValue>> SamplesArr;
	SamplesArr.Reserve(ActiveRouteTrace.Num());
	for (const FMurimRouteTraceSample& S : ActiveRouteTrace)
	{
		TSharedRef<FJsonObject> SObj = MakeShared<FJsonObject>();
		SObj->SetNumberField(TEXT("frameIndex"), S.FrameIndex);
		TArray<TSharedPtr<FJsonValue>> PosArr;
		PosArr.Add(MakeShared<FJsonValueNumber>(S.PositionCm.X));
		PosArr.Add(MakeShared<FJsonValueNumber>(S.PositionCm.Y));
		PosArr.Add(MakeShared<FJsonValueNumber>(S.PositionCm.Z));
		SObj->SetArrayField(TEXT("posCm"), PosArr);
		SObj->SetNumberField(TEXT("yawDeg"), S.YawDeg);
		SObj->SetNumberField(TEXT("pitchDeg"), S.PitchDeg);
		SObj->SetBoolField(TEXT("blockingHit"), S.bHadBlockingHit);
		SamplesArr.Add(MakeShared<FJsonValueObject>(SObj));
	}
	Root->SetArrayField(TEXT("samples"), SamplesArr);
	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	WriteSanitizedJsonArtifact(ActiveRouteOutputName, OutJson);
}

bool UMurimPlaytestHookSubsystem::CaptureContinuousRecordingFrame(const UMurimTimeWeatherSubsystem* TW)
{
	if (!bContinuousRecordingActive)
	{
		return false;
	}
	const FString FramePath =
	    FPaths::Combine(ContinuousRecordDir, FString::Printf(TEXT("frame_%06d.png"), ContinuousRecordFrameIndex));
	if (auto* Queue = GetExtraState(this).MotionPng.Get())
	{
		if (!Queue->BeginRequest(ContinuousRecordFrameIndex, ContinuousRecordMaxFrames, GFrameCounter, FramePath))
		{
			return false;
		}
		if (bOffscreenSceneFallbackForCapture || FScreenshotRequest::IsScreenshotRequested() || !GEngine ||
		    !GEngine->GameViewport || !GEngine->GameViewport->Viewport)
		{
			Queue->RejectViewport();
			return false;
		}
	}
	else if (ContinuousRecordFrameIndex >= ContinuousRecordMaxFrames)
	{
		return false;
	}
	FMurimRecordedClipFrame Fr;
	Fr.FrameIndex = ContinuousRecordFrameIndex;
	Fr.PtsSec = static_cast<double>(ContinuousRecordFrameIndex) / static_cast<double>(ContinuousRecordFps);
	Fr.TickInDay = TW ? TW->GetTickInDay() : 0;
	Fr.bPaused = TW ? TW->IsPaused() : false;
	ContinuousRecordedFrames.Add(Fr);
	++ContinuousRecordFrameIndex;
	static const bool bWriteFrameMeta = FParse::Param(FCommandLine::Get(), TEXT("PlaytestFrameMetadata"));
	if (bOffscreenSceneFallbackForCapture)
	{
		return CaptureSceneAndUiOffscreenToPng(FramePath, ExpectedCaptureWidth, ExpectedCaptureHeight, bWriteFrameMeta);
	}
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		return RequestPlaytestScreenshot(FramePath, false, bWriteFrameMeta);
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::AdvanceContinuousRecordingAndRoute(float DeltaTime, AMurimGhostCamera* GhostCamera,
                                                                     UMurimTimeWeatherSubsystem* TW)
{
	if (!bRouteFollowingActive)
	{
		return false;
	}
	if (!GhostCamera || ActiveRouteFrameCount >= ActiveRouteMaxFrames)
	{
		bRouteFollowingActive = false;
		FlushActiveRouteTraceArtifact(false);
		return false;
	}

	while (ActiveRouteWaypointIndex < ActiveRouteWaypointsCm.Num())
	{
		const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
		const FVector CurPos(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
		if (FVector::Dist(ActiveRouteWaypointsCm[ActiveRouteWaypointIndex], CurPos) > 45.0)
		{
			break;
		}
		++ActiveRouteWaypointIndex;
	}

	if (ActiveRouteWaypointIndex >= ActiveRouteWaypointsCm.Num())
	{
		bRouteFollowingActive = false;
		FlushActiveRouteTraceArtifact(true);
		return false;
	}

	const FVector TargetWp = ActiveRouteWaypointsCm[ActiveRouteWaypointIndex];
	bool bBlockingHit = false;
	GhostCamera->StepPlaytestRouteTowards(TargetWp, ActiveRouteSpeedCmPerSec, static_cast<double>(DeltaTime),
	                                      bBlockingHit, bActiveRouteKeepsFacing);
	const FMurimGhostCameraPose& PostPose = GhostCamera->GetPose();
	FMurimRouteTraceSample Sample;
	Sample.FrameIndex = ActiveRouteFrameCount;
	Sample.PositionCm = FVector(PostPose.PositionCm.X, PostPose.PositionCm.Y, PostPose.PositionCm.Z);
	Sample.YawDeg = PostPose.YawDeg;
	Sample.PitchDeg = PostPose.PitchDeg;
	Sample.bHadBlockingHit = bBlockingHit;
	ActiveRouteTrace.Add(Sample);

	if (FVector::Dist(TargetWp, Sample.PositionCm) <= 45.0)
	{
		++ActiveRouteWaypointIndex;
	}
	++ActiveRouteFrameCount;
	if (bContinuousRecordingActive)
	{
		// Game-instance tickables run after the world's camera update. Re-evaluate the active
		// ghost's POV at the new pose without advancing effects or breaking temporal history.
		if (AMurimPlayerController* PC = ResolvePlayerController();
		    PC && PC->PlayerCameraManager && PC->GetViewTarget() == GhostCamera)
		{
			PC->PlayerCameraManager->UpdateCamera(0.0f);
		}
		CaptureContinuousRecordingFrame(TW);
	}
	return true;
}

bool UMurimPlaytestHookSubsystem::WriteSanitizedJsonArtifact(const FString& Filename, const FString& JsonContent) const
{
	const FString SafeName = FPaths::GetCleanFilename(Filename);
	const FString FullPath = FPaths::Combine(FPaths::ProjectSavedDir(), PlaytestOutDirRel, SafeName);
	return FFileHelper::SaveStringToFile(JsonContent, *FullPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

AMurimGameMode* UMurimPlaytestHookSubsystem::ResolveGameMode() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
}

AMurimPlayerController* UMurimPlaytestHookSubsystem::ResolvePlayerController() const
{
	const UWorld* World = GetWorld();
	return World ? Cast<AMurimPlayerController>(World->GetFirstPlayerController()) : nullptr;
}

AMurimGhostCamera* UMurimPlaytestHookSubsystem::ResolveGhostCamera() const
{
	const AMurimGameMode* GM = ResolveGameMode();
	return GM ? GM->GetGhostCamera() : nullptr;
}

UMurimTimeWeatherSubsystem* UMurimPlaytestHookSubsystem::ResolveTimeWeather() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
}

#if WITH_DEV_AUTOMATION_TESTS
int32 UMurimPlaytestHookSubsystem::MatchGraphicsPresetForTest(const Scalability::FQualityLevels& Actual,
                                                              float RenderScale, float ScreenPercentage)
{
	return MatchGraphicsPreset(Actual, RenderScale, ScreenPercentage);
}

const TCHAR* UMurimPlaytestHookSubsystem::CaptureMethodForTest(bool bUiOnly, bool bSceneCapture, bool bOffscreen)
{
	return CaptureMethod(bUiOnly, bSceneCapture, bOffscreen);
}

bool UMurimPlaytestHookSubsystem::BuildCaptureMetaJsonForTest(const FString& PngPath, FIntPoint ExpectedSize,
                                                              bool bOffscreenUiOnly, FString& OutMetaJson) const
{
	return BuildCaptureMetaJson(PngPath, ExpectedSize.X, ExpectedSize.Y, bOffscreenUiOnly, OutMetaJson);
}

bool UMurimPlaytestHookSubsystem::WriteCaptureMetaSidecarForTest(const FString& PngPath, FIntPoint ExpectedSize,
                                                                 bool bOffscreenUiOnly) const
{
	return WriteCaptureMetaSidecar(PngPath, ExpectedSize.X, ExpectedSize.Y, bOffscreenUiOnly);
}

UMurimPlaytestHookSubsystem::FMurimPerfSummary UMurimPlaytestHookSubsystem::BuildPerfSummaryForTest() const
{
	return BuildPerfSummary();
}

void UMurimPlaytestHookSubsystem::TriggerScreenshotCallbackForTest(const FString& OutPath, FIntPoint Size,
                                                                   const TArray<FColor>& InBitmap, bool bWriteSidecar)
{
	const int32 PrevW = ExpectedCaptureWidth;
	const int32 PrevH = ExpectedCaptureHeight;
	if (Size.X > 0 && Size.Y > 0)
	{
		ExpectedCaptureWidth = Size.X;
		ExpectedCaptureHeight = Size.Y;
	}
	PendingScreenshotPath = OutPath;
	bPendingScreenshotWriteSidecar = bWriteSidecar;
	HandleScreenshotCaptured(Size.X, Size.Y, InBitmap);
	ExpectedCaptureWidth = PrevW;
	ExpectedCaptureHeight = PrevH;
}

bool UMurimPlaytestHookSubsystem::SimulateScreenshotTimeoutForTest(const FString& OutPath, int32 TimeoutFrames,
                                                                   bool bHasViewport)
{
	bWaitingForScreenshot = true;
	bScreenshotCallbackCompleted = false;
	PendingScreenshotPath = OutPath;
	ScreenshotTimeoutFrames = TimeoutFrames;
	return UpdateScreenshotWaitInternal(bHasViewport);
}

void UMurimPlaytestHookSubsystem::SeedDirtyCaptureWaitStateForTest()
{
	bOffscreenSceneFallbackForCapture = true;
	ResolutionSettleWaitFrames = 7;
	ConsecutiveSettledFrames = 3;
	LastObservedViewportSize = FIntPoint(1280, 720);
	LastObservedBackbufferSize = FIntPoint(1280, 720);
	RenderWaitPolls = 12;
	RenderWaitPostFlushFrames = 2;
	bRenderWaitTextureFlushed = true;
}

bool UMurimPlaytestHookSubsystem::IsCaptureWaitStateCleanForTest() const
{
	return !bOffscreenSceneFallbackForCapture && ResolutionSettleWaitFrames == 0 && ConsecutiveSettledFrames == 0 &&
	       LastObservedViewportSize == FIntPoint::ZeroValue && LastObservedBackbufferSize == FIntPoint::ZeroValue &&
	       RenderWaitPolls == 0 && RenderWaitPostFlushFrames == 0 && !bRenderWaitTextureFlushed;
}
#endif
#endif
