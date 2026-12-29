#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/ComboBoxString.h"
#include "Components/Image.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/DamageEvents.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/UserInterfaceSettings.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "ImageUtils.h"
#include "Input/Events.h"
#include "Layout/ArrangedChildren.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/ConfigCacheIni.h"
#include "Tests/MurimCityDataScope.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "UObject/GarbageCollection.h"
#include "UObject/Package.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "MurimCultivationModel.h"
#include "Rendering/SlateRenderer.h"
#include "RenderingThread.h"
#include "Settings/MurimUserSettings.h"
#include "Slate/WidgetRenderer.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "TextureResource.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPassTimeModalWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimReticlePromptWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "UI/MurimUISubsystem.h"

namespace
{
constexpr EAutomationTestFlags GMurimUiTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FMurimUiTestRig
{
	TUniquePtr<FMurimScopedTestWorld> ScopedWorld;
	UWorld* World = nullptr;
	AMurimGameMode* GM = nullptr;
	AMurimPlayerController* PC = nullptr;
	AMurimGhostCamera* GhostCamera = nullptr;
	UMurimTimeWeatherSubsystem* TW = nullptr;
	UMurimUISubsystem* UI = nullptr;

	bool Init()
	{
		ScopedWorld = MakeUnique<FMurimScopedTestWorld>(false, AMurimGameMode::StaticClass());
		World = ScopedWorld->World;
		if (!World)
		{
			return false;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector,
		                                               FRotator::ZeroRotator, SpawnParams);
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();

		GM = World->GetAuthGameMode<AMurimGameMode>();
		TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		UI = World->GetSubsystem<UMurimUISubsystem>();
		GhostCamera = GM ? GM->GetGhostCamera() : nullptr;
		if (UI)
		{
			UI->EnsureUiInitialized();
		}
		return GM && PC && GhostCamera && TW && UI;
	}
};

void VerifyScalabilityAndCvarsT18(FAutomationTestBase& Test, const FString& TempIni)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	Test.TestNotNull(TEXT("T-ENG-18 UMurimUserSettings valid"), Settings);
	if (!Settings)
	{
		return;
	}

	const EMurimGraphicsQualityPreset Presets[] = {
	    EMurimGraphicsQualityPreset::Low, EMurimGraphicsQualityPreset::Medium, EMurimGraphicsQualityPreset::High,
	    EMurimGraphicsQualityPreset::Epic, EMurimGraphicsQualityPreset::Cinematic};
	for (const EMurimGraphicsQualityPreset Preset : Presets)
	{
		FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
		DG.GraphicsQualityPreset = Preset;
		DG.UpscalerMode = EMurimUpscalerMode::TSR;
		DG.RenderScalePct = 75.0f;
		DG.UpscalerSharpness = 0.60f;
		Settings->ApplyDisplayAndGraphicsSettings(DG, TempIni);
		Test.TestEqual(TEXT("T-ENG-18 Scalability ViewDistanceQuality synced"),
		               Scalability::GetQualityLevels().ViewDistanceQuality, static_cast<int32>(Preset));
	}

	const IConsoleVariable* ScreenPctCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	const IConsoleVariable* SharpenCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Tonemapper.Sharpen"));
	Test.TestNotNull(TEXT("T-ENG-18 r.ScreenPercentage CVar exists"), ScreenPctCvar);
	Test.TestNotNull(TEXT("T-ENG-18 r.Tonemapper.Sharpen CVar exists"), SharpenCvar);
	if (ScreenPctCvar && SharpenCvar)
	{
		Test.TestTrue(TEXT("T-ENG-18 r.ScreenPercentage == 75"),
		              FMath::IsNearlyEqual(ScreenPctCvar->GetFloat(), 75.0f, 0.5f));
		Test.TestTrue(TEXT("T-ENG-18 r.Tonemapper.Sharpen == 0.60"),
		              FMath::IsNearlyEqual(SharpenCvar->GetFloat(), 0.60f, 0.02f));
	}
	Test.TestFalse(TEXT("T-ENG-18 Render scale disabled for DLAA"),
	               UMurimUserSettings::IsRenderScaleSliderEnabled(EMurimUpscalerMode::DLAA));
	Test.TestTrue(TEXT("T-ENG-18 TSR always supported"),
	              UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::TSR));
}

void VerifyDropdownAndContrastT18(FAutomationTestBase& Test, UMurimSettingsModalWidget* Modal,
                                  const UMurimUIStyleHelper* Helper)
{
	if (!Modal || !Modal->WidgetTree || !Helper)
	{
		return;
	}
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	const TCHAR* ComboNames[] = {TEXT("WindowModeCombo"), TEXT("ResolutionCombo"), TEXT("QualityPresetCombo"),
	                             TEXT("UpscalerModeCombo")};
	for (const TCHAR* Name : ComboNames)
	{
		const UComboBoxString* Combo = Cast<UComboBoxString>(Modal->WidgetTree->FindWidget(Name));
		Test.TestNotNull(TEXT("T-ENG-18 ComboBox widget exists"), Combo);
		if (!Combo)
		{
			continue;
		}
		const FLinearColor FgColor = Combo->GetForegroundColor().GetSpecifiedColor();
		Test.TestFalse(TEXT("T-ENG-18 ComboBox foreground is not black"), FgColor.Equals(FLinearColor::Black, 0.05f));
		Test.TestTrue(TEXT("T-ENG-18 ComboBox foreground is warm ivory"), FgColor.Equals(Theme.WarmIvoryText, 1e-3f));
		Test.TestTrue(TEXT("T-ENG-18 ComboBox OnGenerateWidgetEvent bound"), Combo->OnGenerateWidgetEvent.IsBound());
	}

	const auto ComputeContrastOverSnow = [](const FLinearColor& Fg, const FLinearColor& Bg) -> float
	{
		const float Alpha = FMath::Clamp(Bg.A, 0.0f, 1.0f);
		const FLinearColor Snow(0.90f, 0.90f, 0.90f, 1.0f);
		const FLinearColor EffectiveBg(Bg.R * Alpha + Snow.R * (1.0f - Alpha), Bg.G * Alpha + Snow.G * (1.0f - Alpha),
		                               Bg.B * Alpha + Snow.B * (1.0f - Alpha), 1.0f);
		const float LumFg = 0.2126f * Fg.R + 0.7152f * Fg.G + 0.0722f * Fg.B;
		const float LumBg = 0.2126f * EffectiveBg.R + 0.7152f * EffectiveBg.G + 0.0722f * EffectiveBg.B;
		return (FMath::Max(LumFg, LumBg) + 0.05f) / (FMath::Min(LumFg, LumBg) + 0.05f);
	};

	const FMurimControlVisualSpec DisSpec = Helper->GetControlVisualSpec(EMurimControlState::Disabled);
	Test.TestTrue(TEXT("T-ENG-18 Disabled button contrast >= 4.5:1 over Winter snow"),
	              ComputeContrastOverSnow(DisSpec.TextColor, DisSpec.BackgroundColor) >= 4.5f);
	const float LumFg = 0.2126f * DisSpec.TextColor.R + 0.7152f * DisSpec.TextColor.G + 0.0722f * DisSpec.TextColor.B;
	const float LumBg =
	    0.2126f * DisSpec.BackgroundColor.R + 0.7152f * DisSpec.BackgroundColor.G + 0.0722f * DisSpec.BackgroundColor.B;
	const float DisabledButtonContrast = (FMath::Max(LumFg, LumBg) + 0.05f) / (FMath::Min(LumFg, LumBg) + 0.05f);
	Test.TestTrue(TEXT("T-ENG-18 Disabled Apply text contrast >= 4.5:1 over #1E1C1A card"),
	              DisabledButtonContrast >= 4.5f);
	if (const UWidget* ApplyWidget = Modal->WidgetTree->FindWidget(TEXT("DisplayApplyBtn")))
	{
		Test.TestEqual(
		    TEXT("T-ENG-18 Disabled Apply button uses HitTestInvisible without Slate DisabledEffect dimming"),
		    static_cast<uint8>(ApplyWidget->GetVisibility()), static_cast<uint8>(ESlateVisibility::HitTestInvisible));
	}
}

void CollectInteractiveBoundsRecursive(const TSharedRef<SWidget>& Widget, const FGeometry& Geo,
                                       TArray<TPair<FName, FSlateRect>>& OutControls)
{
	if (Widget->GetVisibility() == EVisibility::Collapsed || Widget->GetVisibility() == EVisibility::Hidden)
	{
		return;
	}
	const FName TypeName = Widget->GetType();
	if (TypeName == TEXT("SButton") || TypeName == TEXT("SCheckBox") || TypeName == TEXT("SSlider") ||
	    TypeName == TEXT("SComboButton") || TypeName == TEXT("STextBlock"))
	{
		OutControls.Emplace(TypeName, Geo.GetLayoutBoundingRect());
		if (TypeName != TEXT("STextBlock"))
		{
			return;
		}
	}
	FArrangedChildren Arranged(EVisibility::All);
	Widget->ArrangeChildren(Geo, Arranged);
	for (int32 Idx = 0; Idx < Arranged.Num(); ++Idx)
	{
		const FArrangedWidget& Child = Arranged[Idx];
		CollectInteractiveBoundsRecursive(Child.Widget, Child.Geometry, OutControls);
	}
}

void VerifyWidgetTreeFitsViewport(FAutomationTestBase& Test, UUserWidget* Widget, const FIntPoint& Vp, float DpiScale,
                                  UTextureRenderTarget2D* RT, FWidgetRenderer& Renderer, bool bCheckControlsDisjoint)
{
	if (!Widget)
	{
		return;
	}
	const FVector2D LocalVpSize = FVector2D(Vp) / DpiScale;
	const FGeometry RootGeo = FGeometry::MakeRoot(LocalVpSize, FSlateLayoutTransform(DpiScale));
	const FSlateRect ViewportRect(0.0f, 0.0f, static_cast<float>(Vp.X), static_cast<float>(Vp.Y));

	TSharedRef<SWidget> SlateRoot = Widget->TakeWidget();
	SlateRoot->SlatePrepass(DpiScale);
	Renderer.DrawWidget(RT, SlateRoot, DpiScale, LocalVpSize, 0.016f);

	const FVector2D Desired = SlateRoot->GetDesiredSize();
	Test.TestTrue(TEXT("T-ENG-18 Desired width fits scaled viewport"), Desired.X <= LocalVpSize.X + 1.0f);
	Test.TestTrue(TEXT("T-ENG-18 Desired height fits scaled viewport"), Desired.Y <= LocalVpSize.Y + 1.0f);

	if (!bCheckControlsDisjoint)
	{
		return;
	}

	TArray<TPair<FName, FSlateRect>> ControlRects;
	CollectInteractiveBoundsRecursive(SlateRoot, RootGeo, ControlRects);
	for (int32 i = 0; i < ControlRects.Num(); ++i)
	{
		const FSlateRect& R = ControlRects[i].Value;
		Test.TestTrue(TEXT("T-ENG-18 Control rect has positive area"), R.GetSize().X > 2.0f && R.GetSize().Y > 2.0f);
		Test.TestTrue(TEXT("T-ENG-18 Control rect within viewport"),
		              R.Left >= ViewportRect.Left - 2.0f && R.Top >= ViewportRect.Top - 2.0f &&
		                  R.Right <= ViewportRect.Right + 2.0f && R.Bottom <= ViewportRect.Bottom + 2.0f);
		if (ControlRects[i].Key == TEXT("STextBlock"))
		{
			continue;
		}
		for (int32 j = i + 1; j < ControlRects.Num(); ++j)
		{
			if (ControlRects[j].Key == TEXT("STextBlock"))
			{
				continue;
			}
			const FSlateRect& Other = ControlRects[j].Value;
			const FSlateRect Shrunk(R.Left + 1.0f, R.Top + 1.0f, R.Right - 1.0f, R.Bottom - 1.0f);
			const bool bDisjoint = (Shrunk.Right <= Other.Left + 0.5f) || (Other.Right <= Shrunk.Left + 0.5f) ||
			                       (Shrunk.Bottom <= Other.Top + 0.5f) || (Other.Bottom <= Shrunk.Top + 0.5f);
			Test.TestTrue(TEXT("T-ENG-18 No overlap between interactive siblings"), bDisjoint);
		}
	}
}

void VerifyMultiAspectBoundsT18(FAutomationTestBase& Test, FMurimUiTestRig& Setup)
{
	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimHudBarWidget* HudBar = Setup.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	if (!Modal || !PassTime || !HudBar || !Compass || !Reticle)
	{
		return;
	}

	const FIntPoint Viewports[] = {FIntPoint(1280, 720), FIntPoint(1920, 1080), FIntPoint(1920, 1200),
	                               FIntPoint(2560, 1440), FIntPoint(3440, 1440)};
	const EMurimSettingsTab Tabs[] = {EMurimSettingsTab::Display, EMurimSettingsTab::Graphics,
	                                  EMurimSettingsTab::Camera, EMurimSettingsTab::ControlsReference};
	const UUserInterfaceSettings* UiSettings = GetDefault<UUserInterfaceSettings>();

	for (const FIntPoint& Vp : Viewports)
	{
		const float CurveDpi = UiSettings ? FMath::Max(0.5f, UiSettings->GetDPIScaleBasedOnSize(Vp)) : 1.0f;
		UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
		RT->RenderTargetFormat = RTF_RGBA8;
		RT->ClearColor = FLinearColor(0.05f, 0.05f, 0.05f, 1.0f);
		RT->InitAutoFormat(Vp.X, Vp.Y);
		RT->UpdateResourceImmediate(true);
		FWidgetRenderer Renderer(true, true);

		for (const EMurimSettingsTab Tab : Tabs)
		{
			Modal->SelectTab(Tab);
			VerifyWidgetTreeFitsViewport(Test, Modal, Vp, CurveDpi, RT, Renderer, true);
		}
		VerifyWidgetTreeFitsViewport(Test, PassTime, Vp, CurveDpi, RT, Renderer, true);
		VerifyWidgetTreeFitsViewport(Test, HudBar, Vp, CurveDpi, RT, Renderer, false);
		VerifyWidgetTreeFitsViewport(Test, Compass, Vp, CurveDpi, RT, Renderer, false);
		VerifyWidgetTreeFitsViewport(Test, Reticle, Vp, CurveDpi, RT, Renderer, false);
	}
}

bool CaptureWidgetToBitmap(UUserWidget* Widget, int32 W, int32 H, TArray<FColor>& OutBitmap,
                           FLinearColor ClearCol = FLinearColor(0.07f, 0.068f, 0.065f, 1.0f))
{
	if (!Widget || W <= 0 || H <= 0)
	{
		return false;
	}
	UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
	RT->RenderTargetFormat = RTF_RGBA8;
	RT->ClearColor = ClearCol;
	RT->InitAutoFormat(W, H);
	RT->UpdateResourceImmediate(true);

	FWidgetRenderer* Renderer = new FWidgetRenderer(true, false);
	Renderer->DrawWidget(RT, Widget->TakeWidget(), FVector2D(W, H), 0.0f);
	FlushRenderingCommands();
	delete Renderer;

	FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
	if (!Res || !Res->ReadPixels(OutBitmap))
	{
		return false;
	}
	return OutBitmap.Num() == W * H;
}

void AlphaCompositeOver(const TArray<FColor>& TopLayer, TArray<FColor>& BottomLayer)
{
	const int32 Count = FMath::Min(TopLayer.Num(), BottomLayer.Num());
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FColor& Src = TopLayer[Idx];
		if (Src.A == 0)
		{
			continue;
		}
		if (Src.A == 255)
		{
			BottomLayer[Idx] = Src;
			continue;
		}
		FColor& Dst = BottomLayer[Idx];
		const float A = static_cast<float>(Src.A) / 255.0f;
		const float InvA = 1.0f - A;
		Dst.R = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.R * A + Dst.R * InvA), 0, 255));
		Dst.G = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.G * A + Dst.G * InvA), 0, 255));
		Dst.B = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.B * A + Dst.B * InvA), 0, 255));
		Dst.A = 255;
	}
}

struct FPixelCanvas
{
	TArray<FColor>& Pixels;
	int32 Width = 0;
	int32 Height = 0;
};

void BlitTile(const FPixelCanvas& Src, FPixelCanvas Dst, const FIntPoint& Origin, const FIntPoint& TileSize)
{
	for (int32 Y = 0; Y < TileSize.Y; ++Y)
	{
		const int32 DstY = Origin.Y + Y;
		if (DstY < 0 || DstY >= Dst.Height)
		{
			continue;
		}
		const int32 SrcY = FMath::Clamp((Y * Src.Height) / TileSize.Y, 0, Src.Height - 1);
		for (int32 X = 0; X < TileSize.X; ++X)
		{
			const int32 DstX = Origin.X + X;
			if (DstX < 0 || DstX >= Dst.Width)
			{
				continue;
			}
			const int32 SrcX = FMath::Clamp((X * Src.Width) / TileSize.X, 0, Src.Width - 1);
			FColor Px = Src.Pixels[SrcY * Src.Width + SrcX];
			Px.A = 255;
			Dst.Pixels[DstY * Dst.Width + DstX] = Px;
		}
	}
}
bool ClimbLotusPath(FMurimCultivationModel& Model, EMurimCultivationPath Path, int32 Stages)
{
	while (Model.GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Model.GetRank(Path).StagesEntered;
		const bool bTrial = Model.GetRank(Path).IsAtThreshold();
		Model.Train(Path, Model.GetRemainingSessions(Path));
		if (bTrial)
		{
			const int32 Trial = Model.BeginBreakthrough(Path);
			if (Trial == 0 || !Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success))
			{
				return false;
			}
		}
		if (Model.GetRank(Path).StagesEntered != Before + 1)
		{
			return false;
		}
	}
	return true;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLotusGuardTest, "MurimGame.UI.LotusGuard.LiveSession", GMurimUiTestFlags)
bool FMurimLotusGuardTest::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Rig;
	if (!TestTrue(TEXT("UI world ready"), Rig.Init()))
	{
		return false;
	}
	Rig.GM->SetPlayMode(EMurimPlayMode::Hero);
	Rig.GM->StartNewSession();
	auto* Hero = Rig.GM->GetHero();
	auto* Hud = Rig.UI->GetHudBarWidget();
	auto* Cultivation = Rig.World->GetSubsystem<UMurimCultivationSubsystem>();
	if (!Hero || !Hud || !Cultivation || !TestNotNull(TEXT("Hero has the guard"), Hud->GetLotusGuard()))
	{
		return false;
	}
	const FMurimLotusGuard& Guard = *Hud->GetLotusGuard();
	TestEqual(TEXT("New session has full health"), Guard.Health, 1.0f);
	TestFalse(TEXT("No fictitious reserves"), Guard.Reserves[0] || Guard.Reserves[1] || Guard.Reserves[2]);
	TestEqual(TEXT("Compass stays out of hero view"), Rig.UI->GetCompassWidget()->GetRootWidget()->GetVisibility(),
	          ESlateVisibility::Collapsed);

	Hero->TakeDamage(25.0f, FDamageEvent(), nullptr, nullptr);
	Hud->SyncPlayerHud();
	TestEqual(TEXT("Damage updates health"), Guard.Health, 0.75f);
	TestEqual(TEXT("Six lit petals"), Guard.PetalLight(5), 1.0f);
	TestEqual(TEXT("Seventh petal dark"), Guard.PetalLight(6), 0.0f);
	Hero->SetHealth(68.75f);
	Hud->SyncPlayerHud();
	TestEqual(TEXT("Continuous petal light"), Guard.PetalLight(5), 0.5f);

	auto& Model = Cultivation->GetModel();
	TestTrue(TEXT("Essence first"), ClimbLotusPath(Model, EMurimCultivationPath::Essence, 1));
	Model.TrySpend(EMurimCultivationPath::Essence, 30.0);
	Hud->SyncPlayerHud();
	TestTrue(TEXT("Only the blue path"), !Guard.Reserves[0] && Guard.Reserves[1] && !Guard.Reserves[2]);
	TestEqual(TEXT("Independent reserve"), Guard.Reserves[1].Get(-1.0f), 0.7f);
	Model.Train(EMurimCultivationPath::Body, Model.GetRemainingSessions(EMurimCultivationPath::Body));
	Hud->SyncPlayerHud();
	TestTrue(TEXT("Ready before first realm"), Guard.ReadyTrial == EMurimCultivationPath::Body);
	TestTrue(TEXT("Body and Soul enter"),
	         ClimbLotusPath(Model, EMurimCultivationPath::Body, 1) &&
	             ClimbLotusPath(Model, EMurimCultivationPath::Soul, 1));
	Model.TrySpend(EMurimCultivationPath::Body, 82.0);
	Model.TrySpend(EMurimCultivationPath::Soul, 100.0);
	Hud->SyncPlayerHud();
	TestTrue(TEXT("Fatigue independent of HP"), Guard.bFatigued && !Guard.ReadyTrial && Guard.Health == 0.6875f);
	TestEqual(TEXT("Empty trained path still has a track"), Guard.Reserves[2].Get(-1.0f), 0.0f);
	Hero->TakeDamage(120.0f, FDamageEvent(), nullptr, nullptr);
	Hud->SyncPlayerHud();
	TestEqual(TEXT("Overkill stops at zero"), Guard.Health, 0.0f);
	TestEqual(TEXT("Damage never spends blood"), Guard.Reserves[0].Get(-1.0f), 0.18f);
	Rig.GM->ToggleHudVisibility();
	TestFalse(TEXT("F10 hides everything"), Rig.UI->IsHudActuallyVisible());
	Rig.GM->ToggleHudVisibility();
	TestTrue(TEXT("F10 restores the HUD"), Rig.UI->IsHudActuallyVisible());
	Rig.GM->TogglePlayMode();
	Hud->SyncPlayerHud();
	Rig.UI->GetCompassWidget()->SyncFromWorld();
	TestNull(TEXT("Inspection uses the old badge"), Hud->GetLotusGuard());
	TestEqual(TEXT("Inspection restores compass"), Rig.UI->GetCompassWidget()->GetRootWidget()->GetVisibility(),
	          ESlateVisibility::SelfHitTestInvisible);
	Rig.GM->ReturnToTitle();
	Rig.GM->StartNewSession();
	Rig.GM->TogglePlayMode();
	Hud->SyncPlayerHud();
	TestTrue(TEXT("Reused hero starts fresh even through inspection"),
	         Hud->GetLotusGuard() && Hud->GetLotusGuard()->Health == 1.0f && !Hud->GetLotusGuard()->Reserves[1]);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLotusGuardRender, "MurimGame.UI.LotusGuard.Render",
                                 GMurimUiTestFlags | EAutomationTestFlags::NonNullRHI)
bool FMurimLotusGuardRender::RunTest(const FString& Parameters)
{
	if (!FApp::CanEverRender())
	{
		AddInfo(TEXT("Lotus Guard render requires a graphics device."));
		return true;
	}
	FMurimUiTestRig Rig;
	if (!Rig.Init())
	{
		return false;
	}
	Rig.GM->SetPlayMode(EMurimPlayMode::Hero);
	Rig.GM->StartNewSession();
	auto* Hud = Rig.UI->GetHudBarWidget();
	auto* Cultivation = Rig.World->GetSubsystem<UMurimCultivationSubsystem>();
	if (!Rig.GM->GetHero() || !Hud || !Cultivation)
	{
		return false;
	}
	Rig.GM->GetHero()->SetHealth(75.0f);
	auto& Model = Cultivation->GetModel();
	const double Spend[] = {24, 38, 58};
	for (const EMurimCultivationPath Path :
	     {EMurimCultivationPath::Body, EMurimCultivationPath::Essence, EMurimCultivationPath::Soul})
	{
		ClimbLotusPath(Model, Path, 1);
		Model.TrySpend(Path, Spend[static_cast<int32>(Path)]);
	}
	Hud->SyncPlayerHud();
	const auto RenderGuard = [Hud](int32 W, int32 H, TArray<FColor>& Pixels)
	{
		// The first draw requests vector brushes. Slate uploads their atlas on its next window pass.
		CaptureWidgetToBitmap(Hud, W, H, Pixels);
		{
			FSlateRenderer& Renderer = *FSlateApplication::Get().GetRenderer();
			FSlateRenderer::FScopedAcquireDrawBuffer Buffer(Renderer);
			Renderer.DrawWindows(Buffer.GetDrawBuffer());
		}
		return CaptureWidgetToBitmap(Hud, W, H, Pixels);
	};
	TArray<FColor> Pixels;
	const auto Sample = [&Pixels](int32 W, int32 X, int32 Y)
	{
		return Pixels[(Y * W / 1600) * W + X * W / 1600];
	};
	for (const int32 W : {1920, 2560})
	{
		const int32 H = W * 9 / 16;
		if (!RenderGuard(W, H, Pixels))
		{
			return false;
		}
		const FColor Blood = Sample(W, 165, 774);
		const FColor Essence = Sample(W, 165, 797);
		const FColor Soul = Sample(W, 165, 820);
		TestTrue(TEXT("Blood is red"), Blood.R > Blood.B + 60);
		TestTrue(TEXT("Essence is blue"), Essence.B > Essence.R + 60);
		TestTrue(TEXT("Soul is purple"), Soul.B > Soul.G + 40 && Soul.R > Soul.G + 20);
		TestTrue(TEXT("The empty end stays dark"), Sample(W, 281, 774).R < 110);
		TestTrue(TEXT("Lit and unlit sides of the HP rim"), Sample(W, 113, 797).R > Sample(W, 43, 768).R + 90);
		const FString Output = FPaths::ProjectSavedDir() / FString::Printf(TEXT("Previews/UI/LotusGuard-%d.png"), W);
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(Output), true);
		TArray64<uint8> Png;
		FImageUtils::PNGCompressImageArray(W, H, Pixels, Png);
		TestTrue(TEXT("Render saved"), FFileHelper::SaveArrayToFile(Png, *Output));
	}
	// Cross the former five-second auto-hide threshold twice, with a stop in between.
	auto* Hero = Rig.GM->GetHero();
	Hero->SetHealth(AMurimHeroCharacter::MaxHealth);
	const TSharedRef<SWidget> SlateHud = Hud->TakeWidget();
	double Time = 0.0;
	for (const float Speed : {200.0f, 0.0f, 590.0f})
	{
		Hero->GetHeroMovement()->Velocity = FVector(Speed, 0, 0);
		Time += 6.0;
		SlateHud->Tick(FGeometry(), Time, 6.0f);
		if (!RenderGuard(1920, 1080, Pixels))
		{
			return false;
		}
		const FColor Rim = Sample(1920, 43, 768);
		const FColor Blood = Sample(1920, 165, 774);
		TestTrue(FString::Printf(TEXT("Full HP and reserves stay visible at %.0f cm/s"), Speed),
		         Rim.R > 180 && Blood.R > Blood.B + 60);
	}
	Model.TrySpend(EMurimCultivationPath::Body, 60.0);
	Hud->SyncPlayerHud();
	if (!RenderGuard(1920, 1080, Pixels))
	{
		return false;
	}
	const FColor Diamond = Sample(1920, 50, 722);
	TestTrue(TEXT("Fatigue notice above the lotus"), Diamond.R > Diamond.B + 60);
	return !HasAnyErrors();
}

// T-ENG-07: Lean HUD exploration badge bindings (Year/Season/Day, phase dial, weather; ZERO clock/menu buttons).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHudBarBindingT07Test, "MurimGame.UI.T_ENG_07_HudBarLeanExplorationBadge",
                                 GMurimUiTestFlags)

bool FMurimHudBarBindingT07Test::RunTest(const FString& Parameters)
{
	const FString ThemePath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::UiThemeConfig);
	const int64 ThemeBytes = IFileManager::Get().FileSize(*ThemePath);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json exists and <= 64 KiB"),
	         ThemeBytes > 0 && ThemeBytes <= MurimConfigLimits::MaxJsonFileBytes);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-07 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimUIStyleHelper* Helper = Setup.UI->GetStyleHelper();
	TestNotNull(TEXT("T-ENG-07 StyleHelper valid"), Helper);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json loaded cleanly"), Helper && Helper->DidLoadFromDisk());
	if (Helper)
	{
		TestEqual(TEXT("T-ENG-07 UIThemeConfig schemaVersion == 1"), Helper->GetTheme().SchemaVersion, 1);
		TestTrue(TEXT("T-ENG-07 Cursor default hotspot (0.0625, 0.0625)"),
		         Helper->GetTheme().CursorDefaultHotspot.Equals(FVector2D(0.0625, 0.0625), 1e-4));
	}

	Setup.GM->StartNewSession();
	UMurimHudBarWidget* Hud = Setup.UI->GetHudBarWidget();
	TestNotNull(TEXT("T-ENG-07 HudBarWidget exists"), Hud);
	if (!Hud)
	{
		return false;
	}

	TestEqual(TEXT("T-ENG-07 Initial calendar text"), Hud->GetCalendarText(),
	          FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
	TestEqual(TEXT("T-ENG-07 Initial phase Day"), Hud->GetDayPhaseText(), FString(TEXT("Day")));
	TestEqual(TEXT("T-ENG-07 Initial weather Clear"), Hud->GetWeatherText(), FString(TEXT("Clear")));
	TestTrue(TEXT("T-ENG-07 Initial dial angle == 120.0 deg (14400/43200 = 08:00)"),
	         FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), 120.0f, 0.5f));
	TestFalse(TEXT("T-ENG-07 Retired speed/pause/menu buttons removed from HudBarWidget"),
	          Hud->HasAnyInteractiveButtons());
	TestFalse(TEXT("T-ENG-07 Duplicate SeasonLabelText removed"), Hud->HasDuplicateSeasonLabelWidget());
	TestTrue(TEXT("T-ENG-07 Dial sized for two-row badge (>= 60x60 px)"),
	         Hud->GetDialSizePx().X >= 60.0 && Hud->GetDialSizePx().Y >= 60.0);
	if (const UWidget* HudFrame = Hud->WidgetTree ? Hud->WidgetTree->FindWidget(TEXT("HudBarFrame")) : nullptr)
	{
		const UCanvasPanelSlot* BarSlot = Cast<UCanvasPanelSlot>(HudFrame->Slot);
		TestNotNull(TEXT("T-ENG-07 HudBarFrame lives in CanvasPanelSlot"), BarSlot);
		if (BarSlot)
		{
			const FAnchors Anchors = BarSlot->GetAnchors();
			const FVector2D Align = BarSlot->GetAlignment();
			TestTrue(TEXT("T-ENG-07 ART-012 8C anchored at lower-left"),
			         Anchors.Minimum.X <= 0.05f && Anchors.Minimum.Y >= 0.90f && Align.X <= 0.1f && Align.Y >= 0.95f);
		}
		TestNotNull(TEXT("T-ENG-07 ART-012 8C two-row calendar row present"),
		            Hud->WidgetTree->FindWidget(TEXT("HudCalendarRow")));
		TestNotNull(TEXT("T-ENG-07 ART-012 8C two-row status row present"),
		            Hud->WidgetTree->FindWidget(TEXT("HudStatusRow")));
	}

#if !UE_BUILD_SHIPPING
	const EMurimSeason Seasons[] = {EMurimSeason::Spring, EMurimSeason::Summer, EMurimSeason::Autumn,
	                                EMurimSeason::Winter};
	const TCHAR* SeasonNames[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
	const int32 PhaseTicks[] = {10800, 21600, 34200, 39600};
	const TCHAR* PhaseNames[] = {TEXT("Dawn"), TEXT("Day"), TEXT("Dusk"), TEXT("Night")};
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		Setup.TW->ForceClockState(1, Seasons[Idx], Idx + 1, PhaseTicks[Idx]);
		Hud->RefreshFromTimeWeather();
		TestEqual(TEXT("T-ENG-07 Season label matches"), Hud->GetSeasonText(), FString(SeasonNames[Idx]));
		TestEqual(TEXT("T-ENG-07 Phase label matches"), Hud->GetDayPhaseText(), FString(PhaseNames[Idx]));
		const float ExpectedDial = (static_cast<float>(PhaseTicks[Idx]) / 43200.0f) * 360.0f;
		TestTrue(TEXT("T-ENG-07 Dial angle matches 43200-tick TimeOfDay01"),
		         FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), ExpectedDial, 0.5f));
	}
#endif

	return !HasAnyErrors();
}

// T-ENG-08: Horizontal Compass Ribbon heading tracking (Yaw=-90->N) + quiet 6-district subtitle updates.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCompassRibbonAndDistrictT08Test,
                                 "MurimGame.UI.T_ENG_08_CompassRibbonAndDistricts", GMurimUiTestFlags)

bool FMurimCompassRibbonAndDistrictT08Test::RunTest(const FString& Parameters)
{
	// Centroids of the v0.2.20 city. T_ENG_32 names the district of every lot in the shipped one.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-08 Test rig initialized"), Setup.Init());
	if (!Setup.UI || !Setup.GhostCamera)
	{
		return false;
	}

	Setup.GM->StartNewSession();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	TestNotNull(TEXT("T-ENG-08 CompassWidget exists"), Compass);
	if (!Compass)
	{
		return false;
	}

	if (Compass->WidgetTree)
	{
		TestNotNull(TEXT("T-ENG-08 CompassTrackCanvas exists (auto-sized 360 deg strip host)"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTrackCanvas")));
		TestNotNull(TEXT("T-ENG-08 CompassTrackOverlay exists"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTrackOverlay")));
		TestNotNull(TEXT("T-ENG-08 CompassTicksStrip exists"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTicksStrip")));
		const UWidget* LabelsStrip = Compass->WidgetTree->FindWidget(TEXT("CompassCardinalLabelsStrip"));
		TestNotNull(TEXT("T-ENG-08 CompassCardinalLabelsStrip always present"), LabelsStrip);
		TestTrue(TEXT("T-ENG-08 CompassCardinalLabelsStrip visible"),
		         LabelsStrip && LabelsStrip->GetVisibility() != ESlateVisibility::Collapsed);
		const UBorder* DistFrame = Cast<UBorder>(Compass->WidgetTree->FindWidget(TEXT("CompassDistrictSubtitleFrame")));
		TestNotNull(TEXT("T-ENG-08 CompassDistrictSubtitleFrame lacquer backing exists"), DistFrame);
		TestTrue(TEXT("T-ENG-08 CompassDistrictSubtitleFrame encloses CompassDistrictLabel"),
		         DistFrame && DistFrame->GetContent() == Compass->WidgetTree->FindWidget(TEXT("CompassDistrictLabel")));
		if (const UWidget* TrackOverlay = Compass->WidgetTree->FindWidget(TEXT("CompassTrackOverlay")))
		{
			TSharedRef<SWidget> TrackSlate = const_cast<UWidget*>(TrackOverlay)->TakeWidget();
			TrackSlate->SlatePrepass(1.0f);
			TestTrue(TEXT("T-ENG-08 Compass track desired width spans full 5760 px strip (zero left gap)"),
			         TrackSlate->GetDesiredSize().X >= 5759.0f);
		}
	}

	if (UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget())
	{
		TestTrue(TEXT("T-ENG-08 Live HUD shows persistent ART-029 idle reticle"),
		         Reticle->GetVisibility() != ESlateVisibility::Collapsed);
		TestNotNull(TEXT("T-ENG-08 ReticleContrastHalo exists for day/night readability"),
		            Reticle->WidgetTree ? Reticle->WidgetTree->FindWidget(TEXT("ReticleContrastHalo")) : nullptr);
		TestEqual(TEXT("T-ENG-08 Idle reticle uses ReticleIdlePath"), Reticle->GetReticleTexturePath(),
		          Setup.UI->GetStyleHelper()->GetTheme().ReticleIdlePath);
	}

#if !UE_BUILD_SHIPPING
	// HeadingFromNorthDeg = WrapAngle360(Yaw + 90): -90->0 (N), 0->90 (E), +90->180 (S), 180->270 (W)
	// Also verify BF-02 problem yaws (93.2, 96.0, 175.0, 205.0) stay within symmetric [-720, +720] px translation band.
	const double YawSamples[] = {-90.0, 0.0, 90.0, 180.0, 45.0, 315.0, 93.2, 96.0, 175.0, 205.0};
	const double ExpHeadings[] = {0.0, 90.0, 180.0, 270.0, 135.0, 45.0, 183.2, 186.0, 265.0, 295.0};
	for (int32 Idx = 0; Idx < 10; ++Idx)
	{
		Compass->UpdateFromCameraAndDistrict(static_cast<float>(YawSamples[Idx]),
		                                     TEXT("Twin-Ford Wharves & Timber Docks"));
		TestTrue(TEXT("T-ENG-08 HeadingFromNorthDeg matches Wrap360(Yaw + 90) within 0.2 deg"),
		         FMath::IsNearlyEqual(Compass->GetHeadingFromNorthDeg(), static_cast<float>(ExpHeadings[Idx]), 0.2f));
		TestTrue(TEXT("T-ENG-08 Compass strip translation stays within [-720, +720] px across 360 deg"),
		         FMath::Abs(Compass->GetStripTranslationPx()) <= 720.5f);
	}

	// Cross through all 6 district centroids & confirm quiet subtitle updates
	const FVector DistrictCentroids[6] = {FVector(-16750.0, -6000.0, 350.0), FVector(-750.0, 750.0, 450.0),
	                                      FVector(3500.0, -21250.0, 600.0),  FVector(10750.0, 750.0, 950.0),
	                                      FVector(19250.0, -6000.0, 1500.0), FVector(-1000.0, 22000.0, 2000.0)};
	const TCHAR* ExpectedNames[6] = {TEXT("Twin-Ford Wharves & Timber Docks"), TEXT("Canal Market & Arch Bridges"),
	                                 TEXT("Guild & Maritime Customs Quarter"), TEXT("Lantern & Grand Teahouse Street"),
	                                 TEXT("Terraced Residential Lanes"),       TEXT("Harbor Shrine & Signal Tower")};
	for (int32 Idx = 0; Idx < 6; ++Idx)
	{
		Setup.GhostCamera->SetCameraPoseForPlaytest(DistrictCentroids[Idx].X, DistrictCentroids[Idx].Y,
		                                            DistrictCentroids[Idx].Z, -90.0, 0.0);
		Setup.TW->Tick(0.05f);
		Compass->SyncFromWorld();
		TestEqual(TEXT("T-ENG-08 District subtitle matches centroid district"), Compass->GetDistrictDisplayName(),
		          FString(ExpectedNames[Idx]));
	}
#endif

	return !HasAnyErrors();
}

// T-ENG-09: F10 hides HUD, [E] door / [T] PassTime / [Esc] Menu remain functional while HUD hidden, F10 restores.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimF10PreservedAcrossModalsT09Test,
                                 "MurimGame.UI.T_ENG_09_F10HudTogglePreservedAcrossModals", GMurimUiTestFlags)

bool FMurimF10PreservedAcrossModalsT09Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-09 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-09 HUD visible after Start"), Setup.UI->IsHudActuallyVisible());

	// F10 hides HUD
	Setup.GM->ToggleHudVisibility();
	TestTrue(TEXT("T-ENG-09 bHudHidden true"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD collapsed"), Setup.UI->IsHudActuallyVisible());

	// [T] opens PassTime & closes -> HUD stays hidden
	Setup.GM->HandlePassTimeTogglePressed();
	TestEqual(TEXT("T-ENG-09 PassTimeModal visible"),
	          static_cast<uint8>(Setup.UI->GetPassTimeModalWidget()->GetVisibility()),
	          static_cast<uint8>(ESlateVisibility::Visible));
	Setup.GM->HandleEscapePressed();
	TestTrue(TEXT("T-ENG-09 bHudHidden preserved after PassTime"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD stays hidden after PassTime close"), Setup.UI->IsHudActuallyVisible());

	// [Esc] PauseMenu opens & closes -> HUD stays hidden
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-09 PauseMenu visible"), static_cast<uint8>(Setup.UI->GetPauseMenuWidget()->GetVisibility()),
	          static_cast<uint8>(ESlateVisibility::Visible));
	Setup.GM->HandleEscapePressed();
	TestFalse(TEXT("T-ENG-09 HUD stays hidden after PauseMenu close"), Setup.UI->IsHudActuallyVisible());

	// Second F10 restores HUD
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-09 bHudHidden false after restore"), Setup.GM->IsHudHidden());
	TestTrue(TEXT("T-ENG-09 HUD restored"), Setup.UI->IsHudActuallyVisible());

	// F10 hidden state resets cleanly on ReturnToTitle -> StartNewSession (AC-001 / T-ENG-09)
	Setup.GM->ToggleHudVisibility();
	TestTrue(TEXT("T-ENG-09 bHudHidden true before restart"), Setup.GM->IsHudHidden());
	Setup.GM->ReturnToTitle();
	Setup.GM->StartNewSession();
	TestFalse(TEXT("T-ENG-09 bHudHidden reset to false on Start"), Setup.GM->IsHudHidden());
	TestTrue(TEXT("T-ENG-09 HUD visible after Start"), Setup.UI->IsHudActuallyVisible());

	return !HasAnyErrors();
}

// T-ENG-10: IMC_ModalUI isolates live city camera, door, and HUD inputs behind Title/PassTime/Pause/Settings overlays.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimModalInputIsolationT10Test, "MurimGame.UI.T_ENG_10_ModalInputIsolation",
                                 GMurimUiTestFlags)

bool FMurimModalInputIsolationT10Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-10 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	TestFalse(TEXT("T-ENG-10 LiveCity input disabled on TitleScreen"), Setup.PC->IsLiveCityInputEnabled());
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-10 F10 ignored on TitleScreen"), Setup.GM->IsHudHidden());

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-10 LiveCity input enabled after Start"), Setup.PC->IsLiveCityInputEnabled());

	const auto VerifyInputsBlockedInCurrentModal = [&Setup, this](const TCHAR* Tag)
	{
		const FMurimGhostCameraPose Before = Setup.GhostCamera->GetPose();
		Setup.PC->InjectSyntheticKeyAxis(1, 1, 1, true, false);
		Setup.PC->InjectSyntheticMouseLook(FVector2D(40.0f, -20.0f));
		Setup.PC->InjectSyntheticWheelSteps(3.0f);
		Setup.PC->TriggerReturnHome();
		Setup.PC->TriggerInteractDoor();
		Setup.PC->PlayerTick(0.05f);
		const FMurimGhostCameraPose After = Setup.GhostCamera->GetPose();
		TestTrue(Tag, FVector::Dist(FVector(Before.PositionCm.X, Before.PositionCm.Y, Before.PositionCm.Z),
		                            FVector(After.PositionCm.X, After.PositionCm.Y, After.PositionCm.Z)) < 1e-3);
		TestEqual(Tag, Before.YawDeg, After.YawDeg);
		TestEqual(Tag, Before.ActiveSessionSpeedCmPerSec, After.ActiveSessionSpeedCmPerSec);
	};

	Setup.GM->OpenPassTimeModal();
	TestFalse(TEXT("T-ENG-10 LiveCity disabled in PassTimeModal"), Setup.PC->IsLiveCityInputEnabled());
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement/Look/Wheel blocked in PassTimeModal"));
	Setup.GM->HandlePassTimeTogglePressed(); // T cancels PassTimeModal
	TestEqual(TEXT("T-ENG-10 [T] returns PassTimeModal -> LiveCity"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	Setup.GM->OpenPauseMenu();
	Setup.GM->HandlePassTimeTogglePressed(); // T ignored when PauseMenu open (only closes PassTimeModal)
	TestEqual(TEXT("T-ENG-10 [T] ignored in PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked in PauseMenu"));

	Setup.GM->OpenSettingsModal(EMurimModalCaller::PauseMenu);
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked in SettingsModal"));

	// Esc from Settings returns to PauseMenu, then Esc resumes LiveCity
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-10 Esc returns Settings -> PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-10 Esc resumes LiveCity"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	// Live focus loss clears held input, pauses world clock, blocks world input, and does NOT auto-resume on focus
	// return
	Setup.PC->InjectSyntheticKeyAxis(1, 0, 0, true, false);
	Setup.PC->SimulateApplicationFocusChanged(false);
	TestFalse(TEXT("T-ENG-10 Window focus cleared on focus loss"), Setup.PC->IsWindowFocused());
	TestTrue(TEXT("T-ENG-10 Live focus loss pauses clock"), Setup.TW->IsPaused());
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked after focus loss"));
	Setup.PC->SimulateApplicationFocusChanged(true);
	TestTrue(TEXT("T-ENG-10 Focus return does not auto-resume"), Setup.TW->IsPaused());

	// Focus loss on TitleScreen never stacks PauseMenu
	Setup.GM->ReturnToTitle();
	Setup.PC->SimulateApplicationFocusChanged(false);
	TestEqual(TEXT("T-ENG-10 Title focus loss stays on TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	return !HasAnyErrors();
}

namespace
{
// The hero rows of the Camera tab (v0.3.0): defaults, live apply, limits, saving and reset.
void VerifyHeroCameraRowsT11(FAutomationTestBase& Test, UMurimSettingsModalWidget* Modal, const FString& TempIni)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FMurimHeroCameraOptions Fresh = UMurimUserSettings::GetHeroCameraOptions();
	Test.TestTrue(TEXT("T-ENG-11 Hero defaults: 75 degrees, 3.5 m, no recentring, right shoulder, blur on"),
	              Fresh.FovDeg == 75.0 && Fresh.DistanceScale == 1.0 && !Fresh.bRecenter && !Fresh.bLeftShoulder &&
	                  Fresh.bMotionBlur);
	Test.TestFalse(TEXT("T-ENG-11 Sprint is held by default"), Settings->IsSprintToggleEnabled());
	Test.TestTrue(TEXT("T-ENG-11 Settings and camera agree on the limits"),
	              MurimHeroSettingLimits::MinFovDeg == FMurimHeroCameraConfig{}.MinFovDeg &&
	                  MurimHeroSettingLimits::MaxFovDeg == FMurimHeroCameraConfig{}.MaxFovDeg &&
	                  FMath::IsNearlyEqual(MurimHeroSettingLimits::MinDistanceScale,
	                                       static_cast<float>(FMurimHeroCameraConfig{}.MinDistanceScale)) &&
	                  FMath::IsNearlyEqual(MurimHeroSettingLimits::MaxDistanceScale,
	                                       static_cast<float>(FMurimHeroCameraConfig{}.MaxDistanceScale)));
	int32 Broadcasts = 0;
	const FDelegateHandle Handle = Settings->OnSettingsChanged().AddLambda([&Broadcasts]() { ++Broadcasts; });
	Modal->SetHeroFovDeg(200.0f);
	Test.TestEqual(TEXT("T-ENG-11 Field of view stops at 95"), Modal->GetHeroFovReadoutText(), FString(TEXT("95\u00B0")));
	Modal->SetHeroFovDeg(85.0f);
	Modal->SetHeroDistanceScale(1.2f);
	Modal->SetHeroRecenter(true);
	Modal->SetHeroLeftShoulder(true);
	Modal->SetHeroMotionBlur(false);
	Modal->SetHeroSprintToggle(true);
	Settings->OnSettingsChanged().Remove(Handle);
	Test.TestEqual(TEXT("T-ENG-11 Every hero change is announced"), Broadcasts, 7);
	Test.TestEqual(TEXT("T-ENG-11 Distance readout"), Modal->GetHeroDistanceReadoutText(), FString(TEXT("4.20 m")));

	const FMurimHeroCameraOptions Live = UMurimUserSettings::GetHeroCameraOptions();
	Test.TestTrue(TEXT("T-ENG-11 Hero choices apply at once"),
	              Live.FovDeg == 85.0 && FMath::IsNearlyEqual(Live.DistanceScale, 1.2, 1e-4) && Live.bRecenter &&
	                  Live.bLeftShoulder && !Live.bMotionBlur && Settings->IsSprintToggleEnabled());
	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	Reader->LoadFromConfig(TempIni);
	const FMurimHeroUserSettings Saved = Reader->GetHeroUserSettings();
	Test.TestTrue(TEXT("T-ENG-11 Hero choices are saved"),
	              Saved.FovDeg == 85.0f && FMath::IsNearlyEqual(Saved.DistanceScale, 1.2f, 1e-4f) && Saved.bRecenter &&
	                  Saved.bLeftShoulder && !Saved.bMotionBlur && Saved.bSprintToggle);
	for (const UWidget* Widget : Modal->GetHeroSettingWidgets())
	{
		Test.TestNotNull(TEXT("T-ENG-11 Hero row widget"), Widget);
	}
	Settings->SetHeroUserSettings(FMurimHeroUserSettings{}, TempIni);
}
} // namespace

// T-ENG-11: Settings modal (4 tabs, 5 presets, 3 Camera prefs, Controls Ref, Esc back), Pass Time modal, Reticle, and 5
// ART-014 states.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSettingsPassTimeAndStatesT11Test,
                                 "MurimGame.UI.T_ENG_11_SettingsPassTimeAndStates", GMurimUiTestFlags)

bool FMurimSettingsPassTimeAndStatesT11Test::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_11_Settings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	Settings->ApplyDisplaySettings(EMurimWindowModeOption::BorderlessWindowed, 1920, 1080, true, TempIni);
	Settings->SetCameraSettingsImmediate(1.0f, false, 600.0f, TempIni);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-11 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	TestNotNull(TEXT("T-ENG-11 SettingsModalWidget exists"), Modal);
	TestNotNull(TEXT("T-ENG-11 PassTimeModalWidget exists"), PassTime);
	TestNotNull(TEXT("T-ENG-11 ReticlePromptWidget exists"), Reticle);
	if (!Modal || !PassTime || !Reticle)
	{
		return false;
	}
	Modal->SetConfigIniOverride(TempIni);

	// 1. Settings rules
	Setup.UI->GetTitleScreenWidget()->ClickSettings();
	TestFalse(TEXT("T-ENG-11 Apply disabled initially"), Modal->IsApplyButtonEnabled());
	TestFalse(TEXT("T-ENG-11 Resolution disabled in Borderless"), Modal->IsResolutionDropdownEnabled());
	Modal->SetPendingWindowMode(EMurimWindowModeOption::Windowed);
	TestTrue(TEXT("T-ENG-11 Resolution enabled in Windowed"), Modal->IsResolutionDropdownEnabled());

	Modal->SelectTab(EMurimSettingsTab::Graphics);
	Modal->SetPendingGraphicsPreset(EMurimGraphicsQualityPreset::Low);
	Modal->ClickApplyDisplay();
	TestEqual(TEXT("T-ENG-11 Applied Low preset"), static_cast<uint8>(Settings->GetGraphicsQualityPreset()),
	          static_cast<uint8>(EMurimGraphicsQualityPreset::Low));

	Modal->SelectTab(EMurimSettingsTab::Camera);
	Modal->SetMouseLookSensitivity(1.85f);
	Modal->SetInvertLookY(true);
	Modal->SetBaseFlightSpeedCmPerSec(1200.0f);
	TestTrue(TEXT("T-ENG-11 Sensitivity applied immediately"),
	         FMath::IsNearlyEqual(Settings->GetMouseLookSensitivity(), 1.85f, 1e-3f));
	TestTrue(TEXT("T-ENG-11 InvertLookY applied immediately"), Settings->IsInvertLookYEnabled());
	TestTrue(TEXT("T-ENG-11 BaseFlightSpeed applied immediately"),
	         FMath::IsNearlyEqual(Settings->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f));

	Settings->SetHeroUserSettings(FMurimHeroUserSettings{}, TempIni);
	VerifyHeroCameraRowsT11(*this, Modal, TempIni);
	TestTrue(TEXT("T-ENG-11 Hero rows leave the shared camera settings alone"),
	         FMath::IsNearlyEqual(Settings->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f) &&
	             Settings->IsInvertLookYEnabled());

	Modal->SelectTab(EMurimSettingsTab::ControlsReference);
	TestEqual(TEXT("T-ENG-11 Controls Reference has 12 rows"), Modal->GetControlsReferenceRowCount(), 12);

	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-11 Esc returns Settings -> TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	// 2. Pass Time Modal + 0.50s ink fade + ART-029 8C centered broad phase ring
	Setup.GM->StartNewSession();
	const int32 StartTick = Setup.TW->GetTickInDay();
	Setup.GM->OpenPassTimeModal();
	if (const USizeBox* PassDialSizer =
	        PassTime->WidgetTree ? Cast<USizeBox>(PassTime->WidgetTree->FindWidget(TEXT("PassTimeDialSizer")))
	                             : nullptr)
	{
		TestTrue(TEXT("T-ENG-11 ART-029 8C broad PassTimeDial >= 160 px"),
		         PassDialSizer->GetWidthOverride() >= 160.0f && PassDialSizer->GetHeightOverride() >= 160.0f);
		const UVerticalBoxSlot* DialVSlot = Cast<UVerticalBoxSlot>(PassDialSizer->Slot);
		TestTrue(TEXT("T-ENG-11 ART-029 8C PassTimeDial centered above hour selector"),
		         DialVSlot && DialVSlot->GetHorizontalAlignment() == HAlign_Center);
	}
	else
	{
		AddError(TEXT("T-ENG-11 Missing PassTimeDialSizer in PassTimeModalWidget"));
	}
	if (const UTextBlock* DialPhaseTxt =
	        PassTime->WidgetTree ? Cast<UTextBlock>(PassTime->WidgetTree->FindWidget(TEXT("PassTimeDialPhaseLabel")))
	                             : nullptr)
	{
		TestEqual(TEXT("T-ENG-11 PassTimeDialPhaseLabel shows Day at 08:00"), DialPhaseTxt->GetText().ToString(),
		          FString(TEXT("Day")));
	}
	PassTime->SelectCustomHours(26); // Clamps cleanly to 24
	TestEqual(TEXT("T-ENG-11 Custom hours clamp <= 24"), PassTime->GetSelectedCustomHours(), 24);
	PassTime->SelectPreset(EMurimPassTimePreset::NextDusk);
	PassTime->ClickConfirm();
	TestTrue(TEXT("T-ENG-11 Ink fade started"), Setup.UI->IsPassTimeFadeActive());
	Setup.UI->Tick(0.25f); // Complete fadeOut -> Commit
	Setup.UI->Tick(0.30f); // Complete fadeIn -> Idle
	TestFalse(TEXT("T-ENG-11 Ink fade completed"), Setup.UI->IsPassTimeFadeActive());
	TestEqual(TEXT("T-ENG-11 NextDusk jumped to 32400"), Setup.TW->GetTickInDay(), 32400);
	TestTrue(TEXT("T-ENG-11 Jumped forward past initial tick"), Setup.TW->GetTickInDay() > StartTick);

	// 3. Reticle Idle vs Targeted state & PassTime multi-preset preview states
#if !UE_BUILD_SHIPPING
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::PassTimePreset, EMurimControlState::Hover);
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::PassTimePreset, EMurimControlState::Idle);
#endif
	FMurimDoorTargetInfo TargetInfo;
	TargetInfo.bHasTarget = true;
	TargetInfo.DoorId = TEXT("Door_Test");
	TargetInfo.PromptVerb = TEXT("Open Door");
	Reticle->SetDoorTargetInfo(TargetInfo);
	TestEqual(TEXT("T-ENG-11 Targeted reticle prompt text"), Reticle->GetPromptText(), FString(TEXT("[E] Open Door")));
	TestEqual(TEXT("T-ENG-11 Targeted reticle path"), Reticle->GetReticleTexturePath(),
	          Setup.UI->GetStyleHelper()->GetTheme().ReticleTargetPath);
#if !UE_BUILD_SHIPPING
	{
		FMurimPlaytestStep DoorPromptStep;
		DoorPromptStep.Op = TEXT("assert_ui");
		DoorPromptStep.Target = TEXT("door_prompt_visible");
		DoorPromptStep.bFlag = true;
		TestTrue(TEXT("T-ENG-11 assert_ui door_prompt_visible=true when targeted"),
		         Setup.UI->HandlePlaytestAssertUi(DoorPromptStep));

		FMurimPlaytestStep InteractPromptStep;
		InteractPromptStep.Op = TEXT("assert_ui");
		InteractPromptStep.Target = TEXT("interact_prompt_visible");
		InteractPromptStep.bFlag = true;
		TestTrue(TEXT("T-ENG-11 assert_ui interact_prompt_visible=true when targeted"),
		         Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));
		InteractPromptStep.bFlag = false;
		TestFalse(TEXT("T-ENG-11 assert_ui interact_prompt_visible=false rejected when targeted"),
		          Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));

		Reticle->SetDoorTargetInfo(FMurimDoorTargetInfo{});
		TestTrue(TEXT("T-ENG-11 assert_ui interact_prompt_visible=false when cleared"),
		         Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));
	}
#endif

	// Restore defaults
	Settings->ApplyDisplayAndGraphicsSettings(FMurimDisplayGraphicsSettings{}, TempIni);
	Settings->SetCameraSettingsImmediate(1.0f, false, 600.0f, TempIni);
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

// T-ENG-18: Multi-aspect Slate arranged layout (1280x720..3440x1440) + 5-tier scalability + contrast check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGraphicsAndUiAspectsT18Test,
                                 "MurimGame.UI.T_ENG_18_MultiAspectLayoutAndScalability", GMurimUiTestFlags)

bool FMurimGraphicsAndUiAspectsT18Test::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_18_Settings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-18 Test rig initialized"), Setup.Init());
	if (!Setup.UI || !Setup.GM || !Setup.PC || !Setup.GhostCamera)
	{
		return false;
	}

	VerifyScalabilityAndCvarsT18(*this, TempIni);
	VerifyDropdownAndContrastT18(*this, Setup.UI->GetSettingsModalWidget(), Setup.UI->GetStyleHelper());
	VerifyMultiAspectBoundsT18(*this, Setup);

	UMurimUserSettings::Get()->ApplyDisplayAndGraphicsSettings(FMurimDisplayGraphicsSettings{}, TempIni);
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

#if !UE_BUILD_SHIPPING
// Renders Tier 2 UI fallback layout sheet across 1280x720, 2560x1440, and 3440x1440 to
// Saved/Previews/UI/v020-ui-layout-fallback.png.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRenderUiPreviewSheetTest, "MurimTools.RenderUiPreviewSheet",
                                 GMurimUiTestFlags | EAutomationTestFlags::NonNullRHI)

bool FMurimRenderUiPreviewSheetTest::RunTest(const FString& Parameters)
{
	if (!FApp::CanEverRender())
	{
		AddInfo(TEXT("Skipping RenderUiPreviewSheet because FApp::CanEverRender() is false (-nullrhi)."));
		return true;
	}
	FMurimUiTestRig Setup;
	if (!Setup.Init() || !Setup.UI || !Setup.GM)
	{
		return false;
	}

	UMurimTitleScreenWidget* Title = Setup.UI->GetTitleScreenWidget();
	UMurimHudBarWidget* HudBar = Setup.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimSettingsModalWidget* Settings = Setup.UI->GetSettingsModalWidget();
	if (!Title || !HudBar || !Compass || !Reticle || !PassTime || !Settings)
	{
		return false;
	}

	const int32 SheetW = 2400;
	const int32 SheetH = 1520;
	TArray<FColor> SheetPixels;
	SheetPixels.Init(FColor(18, 17, 16, 255), SheetW * SheetH);
	const FPixelCanvas DstCanvas{SheetPixels, SheetW, SheetH};

	// Tile 1 (Top-Left, 1280x720): Title Screen + Start/Settings/Quit
	Setup.GM->ReturnToTitle();
	TArray<FColor> Tile1;
	if (!CaptureWidgetToBitmap(Title, 1280, 720, Tile1))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile1, 1280, 720}, DstCanvas, FIntPoint(24, 24), FIntPoint(1164, 654));

	// Tile 2 (Top-Right, 2560x1440): Lean Exploration HUD + Horizontal Compass Ribbon + District + Targeted [E] Door
	// Reticle
	Setup.GM->StartNewSession();
	Compass->UpdateFromCameraAndDistrict(-90.0f, TEXT("Twin-Ford Wharves & Timber Docks"));
	FMurimDoorTargetInfo DoorInfo;
	DoorInfo.bHasTarget = true;
	DoorInfo.DoorId = TEXT("LM_BlackMarketDen_Door_01");
	DoorInfo.PromptVerb = TEXT("Open Door");
	Reticle->SetDoorTargetInfo(DoorInfo);

	TArray<FColor> HudBmp, CompBmp, RetBmp;
	if (!CaptureWidgetToBitmap(HudBar, 2560, 1440, HudBmp, FLinearColor(0.08f, 0.10f, 0.13f, 1.0f)))
	{
		return false;
	}
	if (!CaptureWidgetToBitmap(Compass, 2560, 1440, CompBmp, FLinearColor(0, 0, 0, 0)))
	{
		return false;
	}
	if (!CaptureWidgetToBitmap(Reticle, 2560, 1440, RetBmp, FLinearColor(0, 0, 0, 0)))
	{
		return false;
	}
	AlphaCompositeOver(CompBmp, HudBmp);
	AlphaCompositeOver(RetBmp, HudBmp);
	BlitTile(FPixelCanvas{HudBmp, 2560, 1440}, DstCanvas, FIntPoint(1212, 24), FIntPoint(1164, 654));

	// Tile 3 (Bottom-Left, 1280x720): Pass Time Modal
	Setup.GM->OpenPassTimeModal();
	PassTime->SelectPreset(EMurimPassTimePreset::NextDusk);
	TArray<FColor> Tile3;
	if (!CaptureWidgetToBitmap(PassTime, 1280, 720, Tile3))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile3, 1280, 720}, DstCanvas, FIntPoint(24, 702), FIntPoint(1164, 654));

	// Tile 4 (Bottom-Right, 3440x1440): 21:9 Ultrawide Settings -> Camera (3 controls + 5-tier Graphics)
	Setup.GM->OpenSettingsModal(EMurimModalCaller::TitleScreen);
	Settings->SelectTab(EMurimSettingsTab::Camera);
	TArray<FColor> Tile4;
	if (!CaptureWidgetToBitmap(Settings, 3440, 1440, Tile4))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile4, 3440, 1440}, DstCanvas, FIntPoint(1212, 702), FIntPoint(1164, 488));

	const FString OutPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Previews/UI/v020-ui-layout-fallback.png"));
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(OutPath), true);
	TArray64<uint8> PngBytes;
	FImageUtils::PNGCompressImageArray(SheetW, SheetH, SheetPixels, PngBytes);
	TestTrue(TEXT("Preview PNG compressed non-empty"), PngBytes.Num() > 0);
	const bool bSaved = PngBytes.Num() > 0 && FFileHelper::SaveArrayToFile(PngBytes, *OutPath);
	TestTrue(TEXT("Preview PNG written to disk"), bSaved);
	IFileManager::Get().Delete(*OutPath, false, true);
	return bSaved && !HasAnyErrors();
}

// T-ENG-11 / T-ENG-18: Headless UMurimUISubsystem playtest routes + full 6x5 control preview state matrix.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimUiPlaytestRoutesAndPreviewMatrixTest,
                                 "MurimGame.UI.PlaytestRoutesAndControlPreviewMatrix", GMurimUiTestFlags)

bool FMurimUiPlaytestRoutesAndPreviewMatrixTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                        FString::Printf(TEXT("UiRoutes_%s.ini"), *FGuid::NewGuid().ToString()));
	UMurimUserSettings::SetPlaytestIniOverrideForTest(TempIni);

	FMurimUiTestRig Setup;
	if (!TestTrue(TEXT("UI routes test rig initialized"), Setup.Init()))
	{
		UMurimUserSettings::ClearPlaytestIniOverrideForTest();
		IFileManager::Get().Delete(*TempIni, false, true);
		return false;
	}

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimPauseMenuWidget* PauseMenu = Setup.UI->GetPauseMenuWidget();
	UMurimTitleScreenWidget* Title = Setup.UI->GetTitleScreenWidget();
	if (!TestNotNull(TEXT("SettingsModal valid"), Modal) || !TestNotNull(TEXT("PassTime valid"), PassTime) ||
	    !TestNotNull(TEXT("PauseMenu valid"), PauseMenu) || !TestNotNull(TEXT("Title valid"), Title))
	{
		UMurimUserSettings::ClearPlaytestIniOverrideForTest();
		IFileManager::Get().Delete(*TempIni, false, true);
		return false;
	}
	Modal->SetConfigIniOverride(TempIni);

	// 1. HandlePlaytestUiStep: open settings, select all 4 tabs (including Controls aliases & invalid tab).
	FMurimPlaytestStep Step;
	Step.Op = TEXT("ui_open_settings");
	TestTrue(TEXT("ui_open_settings from TitleScreen"), Setup.UI->HandlePlaytestUiStep(Step));
	TestEqual(TEXT("Session entered SettingsModal"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::SettingsModal));

	const TPair<const TCHAR*, EMurimSettingsTab> TabCases[] = {
	    {TEXT("Display"), EMurimSettingsTab::Display},
	    {TEXT("Graphics"), EMurimSettingsTab::Graphics},
	    {TEXT("Camera"), EMurimSettingsTab::Camera},
	    {TEXT("Controls"), EMurimSettingsTab::ControlsReference},
	    {TEXT("ControlsReference"), EMurimSettingsTab::ControlsReference},
	    {TEXT("Controls Reference"), EMurimSettingsTab::ControlsReference},
	    {TEXT("Controls_Reference"), EMurimSettingsTab::ControlsReference},
	};
	for (const auto& TabCase : TabCases)
	{
		FMurimPlaytestStep TabStep;
		TabStep.Op = TEXT("ui_select_settings_tab");
		TabStep.TabName = TabCase.Key;
		TestTrue(FString::Printf(TEXT("ui_select_settings_tab %s"), TabCase.Key),
		         Setup.UI->HandlePlaytestUiStep(TabStep));
		TestEqual(TEXT("Active tab updated"), static_cast<uint8>(Modal->GetActiveTab()),
		          static_cast<uint8>(TabCase.Value));
	}
	{
		FMurimPlaytestStep BadTab;
		BadTab.Op = TEXT("ui_select_settings_tab");
		BadTab.Target = TEXT("NonexistentTab");
		TestFalse(TEXT("Unknown settings tab rejected"), Setup.UI->HandlePlaytestUiStep(BadTab));
	}

	// 2. HandlePlaytestSettingsStep & HandlePlaytestGraphicsPresetStep.
	{
		FMurimPlaytestStep WinStep;
		WinStep.Op = TEXT("ui_set_window_mode");
		WinStep.Speed = static_cast<int32>(EMurimWindowModeOption::Windowed);
		TestTrue(TEXT("ui_set_window_mode Windowed"), Setup.UI->HandlePlaytestUiStep(WinStep));

		FMurimPlaytestStep ResStep;
		ResStep.Op = TEXT("ui_set_resolution");
		ResStep.Width = 1600;
		ResStep.Height = 900;
		TestTrue(TEXT("ui_set_resolution 1600x900"), Setup.UI->HandlePlaytestUiStep(ResStep));

		FMurimPlaytestStep VSyncStep;
		VSyncStep.Op = TEXT("ui_set_vsync");
		VSyncStep.bFlag = false;
		TestTrue(TEXT("ui_set_vsync false"), Setup.UI->HandlePlaytestUiStep(VSyncStep));

		FMurimPlaytestStep InvStep;
		InvStep.Op = TEXT("ui_set_invert_look_y");
		InvStep.bFlag = true;
		TestTrue(TEXT("ui_set_invert_look_y true"), Setup.UI->HandlePlaytestUiStep(InvStep));

		FMurimPlaytestStep SensStep;
		SensStep.Op = TEXT("ui_set_sensitivity");
		SensStep.Sensitivity = 1.6f;
		TestTrue(TEXT("ui_set_sensitivity 1.6"), Setup.UI->HandlePlaytestUiStep(SensStep));

		FMurimPlaytestStep SpeedStep;
		SpeedStep.Op = TEXT("ui_set_base_flight_speed");
		SpeedStep.FlightSpeedCmPerSec = 1050.0f;
		TestTrue(TEXT("ui_set_base_flight_speed 1050"), Setup.UI->HandlePlaytestUiStep(SpeedStep));

		const TCHAR* PresetNames[] = {TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Epic"), TEXT("Cinematic")};
		for (const TCHAR* PresetName : PresetNames)
		{
			FMurimPlaytestStep GfxStep;
			GfxStep.Op = TEXT("ui_set_graphics_preset");
			GfxStep.Target = PresetName;
			GfxStep.bHasRenderScale = true;
			GfxStep.RenderScalePct = 85.0f;
			GfxStep.bHasSharpness = true;
			GfxStep.Sharpness = 0.45f;
			GfxStep.bFlag = (FString(PresetName) == TEXT("High"));
			TestTrue(FString::Printf(TEXT("ui_set_graphics_preset %s"), PresetName),
			         Setup.UI->HandlePlaytestUiStep(GfxStep));
		}
	}

	// 3. HandlePlaytestAssertUi across all supported targets.
	{
		Modal->SelectTab(EMurimSettingsTab::Display);
		Modal->SetPendingWindowMode(EMurimWindowModeOption::Windowed);
		Modal->SetPendingVSync(!UMurimUserSettings::Get()->IsVSyncEnabled());

		FMurimPlaytestStep AssertApply;
		AssertApply.Op = TEXT("assert_ui");
		AssertApply.Target = TEXT("apply_enabled");
		AssertApply.bFlag = true;
		TestTrue(TEXT("assert_ui apply_enabled=true"), Setup.UI->HandlePlaytestUiStep(AssertApply));

		FMurimPlaytestStep AssertRes;
		AssertRes.Op = TEXT("assert_ui");
		AssertRes.Target = TEXT("resolution_enabled");
		AssertRes.bFlag = true;
		TestTrue(TEXT("assert_ui resolution_enabled=true"), Setup.UI->HandlePlaytestUiStep(AssertRes));

		FMurimPlaytestStep AssertTabName;
		AssertTabName.Op = TEXT("assert_ui");
		AssertTabName.Target = TEXT("settings_tab");
		AssertTabName.TabName = TEXT("Display");
		TestTrue(TEXT("assert_ui settings_tab by name"), Setup.UI->HandlePlaytestUiStep(AssertTabName));

		FMurimPlaytestStep AssertTabIdx;
		AssertTabIdx.Op = TEXT("assert_ui");
		AssertTabIdx.Target = TEXT("settings_tab");
		AssertTabIdx.Speed = static_cast<int32>(EMurimSettingsTab::Display);
		TestTrue(TEXT("assert_ui settings_tab by index"), Setup.UI->HandlePlaytestUiStep(AssertTabIdx));

		FMurimPlaytestStep AssertUnknown;
		AssertUnknown.Op = TEXT("assert_ui");
		AssertUnknown.Target = TEXT("unknown_ui_check");
		TestFalse(TEXT("assert_ui unknown target returns false"), Setup.UI->HandlePlaytestUiStep(AssertUnknown));
	}

	// 4. HandlePlaytestControlPreview: ALL 6 control types x ALL 5 states + "all" + colon form + invalid inputs.
	{
		const TPair<const TCHAR*, EMurimControlType> Types[] = {
		    {TEXT("ActionButton"), EMurimControlType::ActionButton},
		    {TEXT("PassTimePreset"), EMurimControlType::PassTimePreset},
		    {TEXT("TabButton"), EMurimControlType::TabButton},
		    {TEXT("CheckboxToggle"), EMurimControlType::CheckboxToggle},
		    {TEXT("Dropdown"), EMurimControlType::Dropdown},
		    {TEXT("Slider"), EMurimControlType::Slider},
		};
		const TPair<const TCHAR*, EMurimControlState> States[] = {
		    {TEXT("Idle"), EMurimControlState::Idle},         {TEXT("Hover"), EMurimControlState::Hover},
		    {TEXT("Pressed"), EMurimControlState::Pressed},   {TEXT("Selected"), EMurimControlState::Selected},
		    {TEXT("Disabled"), EMurimControlState::Disabled},
		};
		for (const auto& TypeEntry : Types)
		{
			for (const auto& StateEntry : States)
			{
				FMurimPlaytestStep PrevStep;
				PrevStep.Op = TEXT("ui_set_control_preview_state");
				PrevStep.ControlType = TypeEntry.Key;
				PrevStep.StateName = StateEntry.Key;
				TestTrue(FString::Printf(TEXT("Control preview %s:%s"), TypeEntry.Key, StateEntry.Key),
				         Setup.UI->HandlePlaytestUiStep(PrevStep));
				TestEqual(TEXT("Previewed state stored"),
				          static_cast<uint8>(Setup.UI->GetPreviewedControlState(TypeEntry.Value)),
				          static_cast<uint8>(StateEntry.Value));
			}
		}

		FMurimPlaytestStep ColonStep;
		ColonStep.Op = TEXT("ui_set_control_preview_state");
		ColonStep.Target = TEXT("checkbox:Hover");
		TestTrue(TEXT("Control preview colon syntax checkbox:Hover"), Setup.UI->HandlePlaytestUiStep(ColonStep));

		FMurimPlaytestStep AllStep;
		AllStep.Op = TEXT("ui_set_control_preview_state");
		AllStep.ControlType = TEXT("all");
		AllStep.StateName = TEXT("Idle");
		TestTrue(TEXT("Control preview all -> Idle"), Setup.UI->HandlePlaytestUiStep(AllStep));

		FMurimPlaytestStep BadState;
		BadState.Op = TEXT("ui_set_control_preview_state");
		BadState.ControlType = TEXT("Slider");
		BadState.StateName = TEXT("Bogus");
		TestFalse(TEXT("Invalid control preview state rejected"), Setup.UI->HandlePlaytestUiStep(BadState));

		FMurimPlaytestStep BadType;
		BadType.Op = TEXT("ui_set_control_preview_state");
		BadType.ControlType = TEXT("BogusWidget");
		BadType.StateName = TEXT("Idle");
		TestFalse(TEXT("Invalid control preview type rejected"), Setup.UI->HandlePlaytestUiStep(BadType));
	}

	// 5. HandlePlaytestCursorPreview: show Default + hide/none/off + assert_ui cursor_preview.
	{
		FMurimPlaytestStep ShowCur;
		ShowCur.Op = TEXT("ui_show_cursor_preview");
		ShowCur.CursorState = TEXT("Default");
		ShowCur.X = 500.0;
		ShowCur.Y = 300.0;
		TestTrue(TEXT("Show cursor preview"), Setup.UI->HandlePlaytestUiStep(ShowCur));
		TestTrue(TEXT("IsCursorPreviewVisible true"), Setup.UI->IsCursorPreviewVisible());
		TestNotNull(TEXT("CursorPreviewWidget created"), Setup.UI->GetCursorPreviewWidget());
		TestEqual(TEXT("Previewed cursor state Default"), static_cast<uint8>(Setup.UI->GetPreviewedCursorState()),
		          static_cast<uint8>(EMurimCursorVisualState::Default));

		FMurimPlaytestStep AssertCur;
		AssertCur.Op = TEXT("assert_ui");
		AssertCur.Target = TEXT("cursor_preview");
		AssertCur.bFlag = true;
		TestTrue(TEXT("assert_ui cursor_preview=true"), Setup.UI->HandlePlaytestUiStep(AssertCur));

		for (const TCHAR* HideTok : {TEXT("hide"), TEXT("none"), TEXT("off")})
		{
			FMurimPlaytestStep HideCur;
			HideCur.Op = TEXT("ui_show_cursor_preview");
			HideCur.CursorState = HideTok;
			TestTrue(FString::Printf(TEXT("Hide cursor preview via %s"), HideTok),
			         Setup.UI->HandlePlaytestUiStep(HideCur));
			TestFalse(TEXT("IsCursorPreviewVisible false"), Setup.UI->IsCursorPreviewVisible());
		}
	}

	// 6. Close settings, test PassTime routes, and click all 11 HandlePlaytestUiClick targets.
	{
		FMurimPlaytestStep CloseSettings;
		CloseSettings.Op = TEXT("ui_close_settings");
		TestTrue(TEXT("ui_close_settings returns to TitleScreen"), Setup.UI->HandlePlaytestUiStep(CloseSettings));
		TestEqual(TEXT("Back at TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
		          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

		auto Click = [&Setup](const TCHAR* Target) -> bool
		{
			FMurimPlaytestStep S;
			S.Op = TEXT("ui_click");
			S.Target = Target;
			return Setup.UI->HandlePlaytestUiStep(S);
		};

		TestTrue(TEXT("ui_click title_settings"), Click(TEXT("title_settings")));
		TestTrue(TEXT("ui_click apply"), Click(TEXT("apply")));
		TestTrue(TEXT("ui_click back"), Click(TEXT("back")));
		TestTrue(TEXT("ui_click start"), Click(TEXT("start")));
		TestEqual(TEXT("Session LiveCity after start"), static_cast<uint8>(Setup.GM->GetSessionState()),
		          static_cast<uint8>(EMurimGameSessionState::LiveCity));

		FMurimPlaytestStep AssertHud;
		AssertHud.Op = TEXT("assert_ui");
		AssertHud.Target = TEXT("hud_visible");
		AssertHud.bFlag = true;
		TestTrue(TEXT("assert_ui hud_visible=true"), Setup.UI->HandlePlaytestUiStep(AssertHud));
		FMurimPlaytestStep AssertRet;
		AssertRet.Op = TEXT("assert_ui");
		AssertRet.Target = TEXT("reticle_visible");
		AssertRet.bFlag = true;
		TestTrue(TEXT("assert_ui reticle_visible=true"), Setup.UI->HandlePlaytestUiStep(AssertRet));

		FMurimPlaytestStep OpenPass;
		OpenPass.Op = TEXT("ui_open_pass_time");
		TestTrue(TEXT("ui_open_pass_time"), Setup.UI->HandlePlaytestUiStep(OpenPass));
		const TCHAR* PassPresets[] = {TEXT("CustomHours"), TEXT("NextDawn"),   TEXT("NextDay"),   TEXT("NextDusk"),
		                              TEXT("NextNight"),   TEXT("PlusOneDay"), TEXT("NextSeason")};
		for (const TCHAR* PresetStr : PassPresets)
		{
			FMurimPlaytestStep SelectPass;
			SelectPass.Op = TEXT("ui_select_pass_time");
			SelectPass.Target = PresetStr;
			SelectPass.Speed = 3;
			TestTrue(FString::Printf(TEXT("ui_select_pass_time %s"), PresetStr),
			         Setup.UI->HandlePlaytestUiStep(SelectPass));
		}
		FMurimPlaytestStep BadPass;
		BadPass.Op = TEXT("ui_select_pass_time");
		BadPass.Target = TEXT("UnknownPreset");
		TestFalse(TEXT("Unknown pass time preset rejected"), Setup.UI->HandlePlaytestUiStep(BadPass));

		TestTrue(TEXT("ui_click pass_time_cancel"), Click(TEXT("pass_time_cancel")));
		TestTrue(TEXT("Re-open pass time"), Setup.UI->HandlePlaytestUiStep(OpenPass));
		TestTrue(TEXT("ui_click pass_time_confirm"), Click(TEXT("pass_time_confirm")));
		Setup.UI->Tick(0.25f);
		Setup.UI->Tick(0.30f);
		TestFalse(TEXT("PassTime fade finished"), Setup.UI->IsPassTimeFadeActive());

		Setup.GM->OpenPauseMenu();
		TestTrue(TEXT("ui_click pause_settings"), Click(TEXT("pause_settings")));
		TestTrue(TEXT("ui_click back from pause settings"), Click(TEXT("back")));
		TestTrue(TEXT("ui_click resume"), Click(TEXT("resume")));
		Setup.GM->OpenPauseMenu();
		TestTrue(TEXT("ui_click pause_quit"), Click(TEXT("pause_quit")));
		TestTrue(TEXT("pause_quit marked WasQuitRequested"), Setup.GM->WasQuitRequested());
		TestTrue(TEXT("ui_click return_to_title"), Click(TEXT("return_to_title")));
		TestTrue(TEXT("ui_click title_quit"), Click(TEXT("title_quit")));
		TestFalse(TEXT("Unknown ui_click target returns false"), Click(TEXT("nonexistent_btn")));
	}

	UMurimUserSettings::ClearPlaytestIniOverrideForTest();
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}
#endif

// T-ENG-11 / T-ENG-18: SettingsModal UMG delegate callbacks + UMurimUIStyleHelper fallback & style builders.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSettingsDelegatesAndStyleHelperTest,
                                 "MurimGame.UI.SettingsModalDelegatesAndStyleHelperFallbacks", GMurimUiTestFlags)

bool FMurimSettingsDelegatesAndStyleHelperTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                        FString::Printf(TEXT("UiDel_%s.ini"), *FGuid::NewGuid().ToString()));
	FMurimUiTestRig Setup;
	if (!TestTrue(TEXT("Settings delegates rig initialized"), Setup.Init()))
	{
		return false;
	}

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	if (!TestNotNull(TEXT("SettingsModalWidget valid"), Modal) || !Modal->WidgetTree)
	{
		return false;
	}
	Modal->SetConfigIniOverride(TempIni);
	Setup.GM->OpenSettingsModal(EMurimModalCaller::TitleScreen);
	// Keep Slate widget alive so NativeConstruct() stays bound until test teardown.
	const TSharedRef<SWidget> KeptModalWidget = Modal->TakeWidget();

	// Tab button OnClicked delegates.
	if (UButton* GraphicsTabBtn = Modal->GetTabGraphicsButtonRefs().Button)
	{
		GraphicsTabBtn->OnClicked.Broadcast();
		TestEqual(TEXT("Graphics tab clicked"), static_cast<uint8>(Modal->GetActiveTab()),
		          static_cast<uint8>(EMurimSettingsTab::Graphics));
		TestEqual(TEXT("Active tab control state Selected"),
		          static_cast<uint8>(Modal->GetTabControlState(EMurimSettingsTab::Graphics)),
		          static_cast<uint8>(EMurimControlState::Selected));
		TestEqual(TEXT("Inactive tab control state Idle"),
		          static_cast<uint8>(Modal->GetTabControlState(EMurimSettingsTab::Display)),
		          static_cast<uint8>(EMurimControlState::Idle));
	}
	if (UButton* CamTabBtn = Modal->GetTabCameraButtonRefs().Button)
	{
		CamTabBtn->OnClicked.Broadcast();
		TestEqual(TEXT("Camera tab clicked"), static_cast<uint8>(Modal->GetActiveTab()),
		          static_cast<uint8>(EMurimSettingsTab::Camera));
	}
	if (UButton* CtrlTabBtn = Modal->GetTabControlsButtonRefs().Button)
	{
		CtrlTabBtn->OnClicked.Broadcast();
		TestEqual(TEXT("Controls tab clicked"), static_cast<uint8>(Modal->GetActiveTab()),
		          static_cast<uint8>(EMurimSettingsTab::ControlsReference));
	}
	if (UButton* DispTabBtn = Modal->GetTabDisplayButtonRefs().Button)
	{
		DispTabBtn->OnClicked.Broadcast();
		TestEqual(TEXT("Display tab clicked"), static_cast<uint8>(Modal->GetActiveTab()),
		          static_cast<uint8>(EMurimSettingsTab::Display));
	}

	// Display & Graphics delegates: ComboBox OnSelectionChanged, OnGenerateWidgetEvent, CheckBox, Sliders.
	if (UComboBoxString* WinCombo = Cast<UComboBoxString>(Modal->GetWindowModeWidget()))
	{
		WinCombo->OnSelectionChanged.Broadcast(TEXT("Windowed"), ESelectInfo::OnMouseClick);
		TestEqual(TEXT("Resolution control state Idle in Windowed"),
		          static_cast<uint8>(Modal->GetResolutionControlState()), static_cast<uint8>(EMurimControlState::Idle));
		WinCombo->OnSelectionChanged.Broadcast(TEXT("Fullscreen"), ESelectInfo::OnMouseClick);
		WinCombo->OnSelectionChanged.Broadcast(TEXT("Borderless Windowed"), ESelectInfo::OnMouseClick);
		TestEqual(TEXT("Resolution control state Disabled in Borderless"),
		          static_cast<uint8>(Modal->GetResolutionControlState()),
		          static_cast<uint8>(EMurimControlState::Disabled));
		if (WinCombo->OnGenerateWidgetEvent.IsBound())
		{
			UWidget* GenItem = WinCombo->OnGenerateWidgetEvent.Execute(TEXT("1920 x 1080"));
			const UTextBlock* GenText = Cast<UTextBlock>(GenItem);
			TestTrue(TEXT("HandleGenerateDropdownItem returns styled UTextBlock"),
			         GenText && GenText->GetText().ToString() == TEXT("1920 x 1080"));
		}
	}
	if (UComboBoxString* ResCombo = Cast<UComboBoxString>(Modal->WidgetTree->FindWidget(TEXT("ResolutionCombo"))))
	{
		ResCombo->OnSelectionChanged.Broadcast(TEXT("1600 x 900"), ESelectInfo::OnMouseClick);
	}
	if (UCheckBox* VSyncBox = Cast<UCheckBox>(Modal->GetVSyncWidget()))
	{
		VSyncBox->OnCheckStateChanged.Broadcast(false);
		TestEqual(TEXT("VSync status readout OFF"), Modal->GetVSyncStatusText(), FString(TEXT("OFF")));
		TestEqual(TEXT("Apply control state Idle when dirty"), static_cast<uint8>(Modal->GetApplyControlState()),
		          static_cast<uint8>(EMurimControlState::Idle));
		VSyncBox->OnCheckStateChanged.Broadcast(true);
		TestEqual(TEXT("VSync status readout ON"), Modal->GetVSyncStatusText(), FString(TEXT("ON")));
	}
	if (UComboBoxString* PresetCombo = Cast<UComboBoxString>(Modal->WidgetTree->FindWidget(TEXT("QualityPresetCombo"))))
	{
		PresetCombo->OnSelectionChanged.Broadcast(TEXT("Low"), ESelectInfo::OnMouseClick);
		PresetCombo->OnSelectionChanged.Broadcast(TEXT("Medium"), ESelectInfo::OnMouseClick);
		PresetCombo->OnSelectionChanged.Broadcast(TEXT("Epic"), ESelectInfo::OnMouseClick);
		PresetCombo->OnSelectionChanged.Broadcast(TEXT("Cinematic"), ESelectInfo::OnMouseClick);
		PresetCombo->OnSelectionChanged.Broadcast(TEXT("High"), ESelectInfo::OnMouseClick);
	}
	if (UComboBoxString* UpscalerCombo =
	        Cast<UComboBoxString>(Modal->WidgetTree->FindWidget(TEXT("UpscalerModeCombo"))))
	{
		UpscalerCombo->OnSelectionChanged.Broadcast(TEXT("TSR"), ESelectInfo::OnMouseClick);
	}
	Modal->SetPendingUpscalerMode(EMurimUpscalerMode::DLAA);
	const bool bDlaaSupported = UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::DLAA);
	TestEqual(TEXT("RenderScale disabled when DLAA supported, else falls back to TSR"),
	          Modal->IsRenderScaleSliderEnabled(), !bDlaaSupported);
	TestFalse(TEXT("Static RenderScaleSliderEnabled is false for DLAA"),
	          UMurimUserSettings::IsRenderScaleSliderEnabled(EMurimUpscalerMode::DLAA));
	Modal->SetPendingUpscalerMode(EMurimUpscalerMode::TSR);
	TestTrue(TEXT("RenderScale enabled for TSR"), Modal->IsRenderScaleSliderEnabled());

	if (USlider* ScaleSlider = Cast<USlider>(Modal->WidgetTree->FindWidget(TEXT("RenderScaleRow_Slider"))))
	{
		ScaleSlider->OnValueChanged.Broadcast(80.0f);
		TestEqual(TEXT("RenderScale readout 80%"), Modal->GetRenderScaleReadoutText(), FString(TEXT("80%")));
	}
	if (USlider* SharpSlider = Cast<USlider>(Modal->WidgetTree->FindWidget(TEXT("SharpnessRow_Slider"))))
	{
		SharpSlider->OnValueChanged.Broadcast(0.65f);
		TestEqual(TEXT("Sharpness readout 0.65"), Modal->GetSharpnessReadoutText(), FString(TEXT("0.65")));
	}

	// Camera & Hero delegates.
	if (USlider* SensSlider = Cast<USlider>(Modal->WidgetTree->FindWidget(TEXT("SensitivityRow_Slider"))))
	{
		SensSlider->OnValueChanged.Broadcast(1.50f);
		TestEqual(TEXT("Sensitivity readout 1.50"), Modal->GetSensitivityReadoutText(), FString(TEXT("1.50")));
	}
	if (UCheckBox* InvBox = Cast<UCheckBox>(Modal->GetInvertLookYWidget()))
	{
		InvBox->OnCheckStateChanged.Broadcast(true);
		TestEqual(TEXT("InvertLookY status ON"), Modal->GetInvertLookYStatusText(), FString(TEXT("ON")));
		InvBox->OnCheckStateChanged.Broadcast(false);
		TestEqual(TEXT("InvertLookY status OFF"), Modal->GetInvertLookYStatusText(), FString(TEXT("OFF")));
	}
	if (USlider* SpeedSlider = Cast<USlider>(Modal->GetBaseFlightSpeedWidget()))
	{
		SpeedSlider->OnValueChanged.Broadcast(950.0f);
		TestEqual(TEXT("BaseFlightSpeed readout 950 cm/s"), Modal->GetBaseFlightSpeedReadoutText(),
		          FString(TEXT("950 cm/s")));
	}
	const TArray<const UWidget*> HeroWidgets = Modal->GetHeroSettingWidgets();
	for (const UWidget* HeroW : HeroWidgets)
	{
		if (USlider* Slider = const_cast<USlider*>(Cast<USlider>(HeroW)))
		{
			Slider->OnValueChanged.Broadcast(Slider->GetMinValue());
		}
		else if (UCheckBox* Check = const_cast<UCheckBox*>(Cast<UCheckBox>(HeroW)))
		{
			Check->OnCheckStateChanged.Broadcast(true);
			Check->OnCheckStateChanged.Broadcast(false);
		}
	}
	TestNotNull(TEXT("Settings divider sizer exists"), Modal->GetDividerSizeBox());
	Modal->ClickBack();
	TestEqual(TEXT("ClickBack returned to TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	// UMurimUIStyleHelper negative LoadThemeConfig fallbacks, brush builders, and 6x5 IsStateApplicable matrix.
	UMurimUIStyleHelper* Helper = NewObject<UMurimUIStyleHelper>();
	const FString BadThemePath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                             FString::Printf(TEXT("BadTheme_%s.json"), *FGuid::NewGuid().ToString()));
	TestFalse(TEXT("Missing theme file falls back cleanly"), Helper->LoadThemeConfig(BadThemePath));
	TestFalse(TEXT("DidLoadFromDisk false on missing theme"), Helper->DidLoadFromDisk());

	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":99}"), *BadThemePath);
	TestFalse(TEXT("Wrong schemaVersion theme falls back cleanly"), Helper->LoadThemeConfig(BadThemePath));

	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":1,\"palette\":{\"panelSlateHex\":\"BAD\"}}"), *BadThemePath);
	TestFalse(TEXT("Malformed palette theme falls back cleanly"), Helper->LoadThemeConfig(BadThemePath));
	IFileManager::Get().Delete(*BadThemePath, false, true);

	// Fallback brushes on missing texture paths.
	const FSlateBrush FallbackNine = Helper->MakeNineSliceBrush(
	    TEXT("/Game/UI/Textures/DoesNotExist_9Slice"), FMargin(0.1f), FLinearColor::Black, FLinearColor::White, 2.0f);
	TestEqual(TEXT("Missing 9-slice falls back to RoundedBox"), static_cast<uint8>(FallbackNine.DrawAs),
	          static_cast<uint8>(ESlateBrushDrawType::RoundedBox));
	const FSlateBrush FallbackImg =
	    Helper->MakeImageBrush(TEXT("/Game/UI/Textures/DoesNotExist_Img"), FVector2D(32.0, 32.0), FLinearColor::White);
	TestEqual(TEXT("Missing image falls back to RoundedBox"), static_cast<uint8>(FallbackImg.DrawAs),
	          static_cast<uint8>(ESlateBrushDrawType::RoundedBox));
	TestTrue(TEXT("Display font clamped size >= 10"), Helper->BuildDisplayFontInfo(4).Size >= 10.0f);
	TestTrue(TEXT("Body font clamped size <= 48"), Helper->BuildBodyFontInfo(99).Size <= 48.0f);

	// IsStateApplicable across all 6 control types x 5 states.
	for (int32 TypeIdx = 0; TypeIdx < 6; ++TypeIdx)
	{
		const EMurimControlType CtrlType = static_cast<EMurimControlType>(TypeIdx);
		TestTrue(TEXT("Idle always applicable"),
		         UMurimUIStyleHelper::IsStateApplicable(CtrlType, EMurimControlState::Idle));
		TestTrue(TEXT("Hover always applicable"),
		         UMurimUIStyleHelper::IsStateApplicable(CtrlType, EMurimControlState::Hover));
		TestTrue(TEXT("Pressed always applicable"),
		         UMurimUIStyleHelper::IsStateApplicable(CtrlType, EMurimControlState::Pressed));
	}
	TestFalse(TEXT("Slider has no Selected state"),
	          UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::Slider, EMurimControlState::Selected));
	TestFalse(TEXT("TabButton has no Disabled state"),
	          UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::TabButton, EMurimControlState::Disabled));
	TestTrue(TEXT("ActionButton has Disabled state"),
	         UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::ActionButton, EMurimControlState::Disabled));

	if (GConfig)
	{
		GConfig->UnloadFile(TempIni);
	}
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

// T-ENG-07 / T-ENG-11: HudBar 4x4x4 display matrix, PassTime all presets, Cursor, Title/Pause, and BaseWidget mouse events.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimUiWidgetsMatrixAndEventsTest,
                                 "MurimGame.UI.HudMatrixPassTimeCursorAndBaseWidgetEvents", GMurimUiTestFlags)

bool FMurimUiWidgetsMatrixAndEventsTest::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	if (!TestTrue(TEXT("Widgets matrix rig initialized"), Setup.Init()))
	{
		return false;
	}
	Setup.GM->StartNewSession();

	UMurimHudBarWidget* Hud = Setup.UI->GetHudBarWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimCursorWidget* Cursor = Setup.UI->GetCursorWidget();
	UMurimTitleScreenWidget* Title = Setup.UI->GetTitleScreenWidget();
	UMurimPauseMenuWidget* PauseMenu = Setup.UI->GetPauseMenuWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	if (!TestNotNull(TEXT("Hud valid"), Hud) || !TestNotNull(TEXT("PassTime valid"), PassTime) ||
	    !TestNotNull(TEXT("Cursor valid"), Cursor) || !TestNotNull(TEXT("Title valid"), Title) ||
	    !TestNotNull(TEXT("PauseMenu valid"), PauseMenu) || !TestNotNull(TEXT("Reticle valid"), Reticle))
	{
		return false;
	}

#if !UE_BUILD_SHIPPING
	// 1. HudBar 4 seasons x 4 weather states x 4 day phases.
	const EMurimSeason Seasons[4] = {EMurimSeason::Spring, EMurimSeason::Summer, EMurimSeason::Autumn,
	                                 EMurimSeason::Winter};
	const EMurimWeatherState Weathers[4] = {EMurimWeatherState::Clear, EMurimWeatherState::OvercastMist,
	                                        EMurimWeatherState::Rain, EMurimWeatherState::Snow};
	const TCHAR* WeatherLabels[4] = {TEXT("Clear"), TEXT("Overcast / Valley Mist"), TEXT("Rain"), TEXT("Snow")};
	const int32 PhaseTicks[4] = {10800, 21600, 34200, 39600};
	for (int32 S = 0; S < 4; ++S)
	{
		for (int32 W = 0; W < 4; ++W)
		{
			Setup.TW->ForceClockState(2, Seasons[S], S + 1, PhaseTicks[W]);
			Setup.TW->ForceWeather(Weathers[W], true);
			Hud->RefreshFromTimeWeather();
			// Cross-season guard: non-winter rejects Snow (-> Clear), winter rejects Rain (-> Overcast / Valley Mist).
			const TCHAR* ExpectedLabel = (S != 3 && W == 3)   ? WeatherLabels[0]
			                             : (S == 3 && W == 2) ? WeatherLabels[1]
			                                                  : WeatherLabels[W];
			TestEqual(TEXT("HudBar weather label matches"), Hud->GetWeatherText(), FString(ExpectedLabel));
			TestFalse(TEXT("HudBar season icon path non-empty"), Hud->GetSeasonIconPath().IsEmpty());
			TestFalse(TEXT("HudBar weather icon path non-empty"), Hud->GetWeatherIconPath().IsEmpty());
		}
	}
	TestEqual(TEXT("HudBar GetYearText"), Hud->GetYearText(), FString(TEXT("Year 2")));
	TestEqual(TEXT("HudBar GetDayText"), Hud->GetDayText(), FString(TEXT("Day 4")));
	TestTrue(TEXT("HudBar padding positive"), Hud->GetHudBarPadding().Left > 0.0f);
#endif

	// 2. PassTime modal: all preset handlers, custom hours increment/decrement, readouts, cancel & confirm.
	Setup.GM->OpenPassTimeModal();
	const TSharedRef<SWidget> KeptPassTimeWidget = PassTime->TakeWidget();
	PassTime->HandleNextDawn();
	TestEqual(TEXT("Selected NextDawn"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::NextDawn));
	PassTime->HandleNextDay();
	TestEqual(TEXT("Selected NextDay"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::NextDay));
	PassTime->HandleNextDusk();
	TestEqual(TEXT("Selected NextDusk"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::NextDusk));
	PassTime->HandleNextNight();
	TestEqual(TEXT("Selected NextNight"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::NextNight));
	PassTime->HandlePlusOneDay();
	TestEqual(TEXT("Selected PlusOneDay"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::PlusOneDay));
	PassTime->HandleNextSeason();
	TestEqual(TEXT("Selected NextSeason"), static_cast<uint8>(PassTime->GetSelectedPreset()),
	          static_cast<uint8>(EMurimPassTimePreset::NextSeason));
	PassTime->HandleSelectCustomHours();
	PassTime->HandleIncreaseHours();
	const int32 AfterInc = PassTime->GetSelectedCustomHours();
	PassTime->HandleDecreaseHours();
	TestEqual(TEXT("Decrease hours decrements by 1"), PassTime->GetSelectedCustomHours(), FMath::Max(1, AfterInc - 1));
	PassTime->SelectCustomHours(0);
	TestEqual(TEXT("Custom hours clamp >= 1"), PassTime->GetSelectedCustomHours(), 1);
	TestFalse(TEXT("PassTime current readout populated"), PassTime->GetCurrentReadoutText().IsEmpty());
	TestTrue(TEXT("PassTime preview readout starts with Advances to:"),
	         PassTime->GetPreviewReadoutText().StartsWith(TEXT("Advances to:")));
	for (int32 PIdx = 0; PIdx <= static_cast<int32>(EMurimPassTimePreset::NextSeason); ++PIdx)
	{
		const FMurimInkButtonRefs& Refs = PassTime->GetPresetButtonRefs(static_cast<EMurimPassTimePreset>(PIdx));
		TestNotNull(TEXT("Preset button refs valid"), Refs.Button.Get());
	}
	PassTime->ClickCancel();
	TestEqual(TEXT("Cancel returns to LiveCity"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	// 3. CursorWidget & TitleScreen / PauseMenu accessors.
	Cursor->BindToPlayerController(Setup.PC);
	Cursor->SetCursorState(EMurimCursorVisualState::Default);
	TestEqual(TEXT("Cursor state Default"), static_cast<uint8>(Cursor->GetCursorState()),
	          static_cast<uint8>(EMurimCursorVisualState::Default));
	TestTrue(TEXT("Cursor hotspot positive"), Cursor->GetCurrentHotspotNormalized().X > 0.0);
	TestFalse(TEXT("Cursor texture path non-empty"), Cursor->GetCurrentTexturePath().IsEmpty());

	Title->SetLoadingCover(true);
	Title->SetLoadingCover(false);
	TestFalse(TEXT("Title wordmark text non-empty"), Title->GetWordmarkTitleText().IsEmpty());
	TestTrue(TEXT("Title coverage fraction < 0.35"), Title->GetOverlayCoverageFraction() < 0.35f);
	TestNotNull(TEXT("Title divider sizer valid"), Title->GetDividerSizeBox());
	TestNotNull(TEXT("PauseMenu divider sizer valid"), PauseMenu->GetDividerSizeBox());

	// 4. UMurimBaseWidget simulated mouse events: modal consumes clicks & wheel; non-consuming HUD passes through.
	const FPointerEvent DummyMouse;
	TestTrue(TEXT("Modal consumes simulated MouseDown"), PassTime->HandleSimulatedMouseDown(DummyMouse).IsEventHandled());
	TestTrue(TEXT("Modal consumes simulated MouseWheel"),
	         PassTime->HandleSimulatedMouseWheel(DummyMouse).IsEventHandled());
	PassTime->HandleSimulatedMouseEnter(DummyMouse);
	PassTime->HandleSimulatedMouseLeave(DummyMouse);

	TestFalse(TEXT("HUD badge passes through simulated MouseDown"),
	          Hud->HandleSimulatedMouseDown(DummyMouse).IsEventHandled());
	TestFalse(TEXT("HUD badge passes through simulated MouseWheel"),
	          Hud->HandleSimulatedMouseWheel(DummyMouse).IsEventHandled());
	Hud->HandleSimulatedMouseEnter(DummyMouse);
	Hud->HandleSimulatedMouseLeave(DummyMouse);

	// 5. Reticle targeted vs animating vs cleared.
	FMurimDoorTargetInfo AnimDoor;
	AnimDoor.bHasTarget = true;
	AnimDoor.DoorId = TEXT("Door_Anim");
	AnimDoor.bIsAnimating = true;
	AnimDoor.PromptVerb = TEXT("Close Door");
	Reticle->SetDoorTargetInfo(AnimDoor);
	TestTrue(TEXT("Reticle reports active door target"), Reticle->HasActiveDoorTarget());
	Reticle->SetDoorTargetInfo(FMurimDoorTargetInfo{});
	TestFalse(TEXT("Reticle clears door target"), Reticle->HasActiveDoorTarget());

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSettingsDropdownSurvivesGCTest, "MurimGame.UI.SettingsDropdownSurvivesGC",
                                 GMurimUiTestFlags)

bool FMurimSettingsDropdownSurvivesGCTest::RunTest(const FString& Parameters)
{
	(void)Parameters;
	FMurimUiTestRig Setup;
	if (!TestTrue(TEXT("Test rig initialized"), Setup.Init()))
	{
		return false;
	}

	const UMurimUISubsystem* ConstUI = Setup.UI;
	FMurimPlaytestStep UnrelatedStep;
	UnrelatedStep.Op = TEXT("start_session");
	TestFalse(TEXT("Unrelated playtest step returns false"), Setup.UI->HandlePlaytestUiStep(UnrelatedStep));
	TestNull(TEXT("Unrelated playtest step does not eagerly construct SettingsModal"), ConstUI->GetSettingsModalWidget());

	FMurimPlaytestStep PresetOutsideModal;
	PresetOutsideModal.Op = TEXT("ui_set_graphics_preset");
	PresetOutsideModal.Target = TEXT("Epic");
	TestFalse(TEXT("ui_set_graphics_preset outside SettingsModal returns false"),
	          Setup.UI->HandlePlaytestUiStep(PresetOutsideModal));
	TestNull(TEXT("ui_set_graphics_preset outside SettingsModal does not construct SettingsModal"),
	         ConstUI->GetSettingsModalWidget());

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	if (!TestNotNull(TEXT("Settings modal created on demand"), Modal))
	{
		return false;
	}
	TSharedRef<SWidget> SlateRoot = Modal->TakeWidget();
	UComboBoxString* WinCombo = Cast<UComboBoxString>(Modal->GetWindowModeWidget());
	if (!TestNotNull(TEXT("WindowModeCombo valid"), WinCombo) ||
	    !TestTrue(TEXT("OnGenerateWidgetEvent bound"), WinCombo->OnGenerateWidgetEvent.IsBound()))
	{
		return false;
	}
	TWeakObjectPtr<UWidget> GeneratedItem(WinCombo->OnGenerateWidgetEvent.Execute(TEXT("Windowed")));
	TestTrue(TEXT("Generated dropdown item valid before GC"), GeneratedItem.IsValid());

	CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);

	TestTrue(TEXT("Generated dropdown UTextBlock stays GC-rooted after CollectGarbage"), GeneratedItem.IsValid());
	SlateRoot->SlatePrepass(1.0f);
	Modal->ReleaseSlateResources(false);
	CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
	TestTrue(TEXT("ReleaseSlateResources(false) does not unroot active dropdown items"), GeneratedItem.IsValid());

	TWeakObjectPtr<UWidget> SecondItem(WinCombo->OnGenerateWidgetEvent.Execute(TEXT("Fullscreen")));
	CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
	TestFalse(TEXT("Subsequent generate prunes un-taken dropdown item"), GeneratedItem.IsValid());
	TestTrue(TEXT("Newly generated dropdown item stays rooted"), SecondItem.IsValid());

	Modal->ReleaseSlateResources(true);
	CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
	TestFalse(TEXT("ReleaseSlateResources(true) unroots and cleans retained dropdown items"), SecondItem.IsValid());
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
