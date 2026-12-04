#include "Playtest/MurimPlaytestTypes.h"

#if !UE_BUILD_SHIPPING

#include "Components/AudioComponent.h"
#include "Components/TextBlock.h"
#include "Components/Widget.h"
#include "Engine/EngineBaseTypes.h"
#include "Layout/ArrangedChildren.h"
#include "Layout/ArrangedWidget.h"
#include "Layout/Geometry.h"
#include "Sound/SoundBase.h"
#include "Tests/Playtest/MurimPlaytestHelpers.h"
#include "UObject/UObjectIterator.h"
#include "Widgets/SWidget.h"
#include "Widgets/SWindow.h"

namespace MurimPlaytest
{
namespace
{
void RestoreLitViewMode(FMurimPlaytestContext& Ctx)
{
#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST
    if (UWorld* World = Ctx.GetWorld())
    {
        if (UGameViewportClient* GVC = World->GetGameViewport())
        {
            if (GVC->ViewModeIndex != VMI_Lit)
            {
                if (AMurimPlayerController* PC = Ctx.GetPlayerController())
                {
                    PC->ConsoleCommand(TEXT("viewmode lit"), false);
                }
                else
                {
                    GVC->SetViewMode(VMI_Lit);
                }
            }
        }
    }
#else
    (void)Ctx;
#endif
}

void CollectLayoutRects(const TSharedRef<SWidget>& Widget, const FGeometry& Geometry,
                        TMap<const SWidget*, FSlateRect>& OutRects)
{
    OutRects.Add(&Widget.Get(), Geometry.GetLayoutBoundingRect());
    FArrangedChildren Arranged(EVisibility::All);
    Widget->ArrangeChildren(Geometry, Arranged);
    for (int32 i = 0; i < Arranged.Num(); ++i)
    {
        CollectLayoutRects(Arranged[i].Widget, Arranged[i].Geometry, OutRects);
    }
}

bool CheckClockPanelTextWithinSlipAtResolution(UMurimClockPanel* ClockPanel, const FVector2D& ViewportSize)
{
    if (!ClockPanel || !ClockPanel->GetSlipContainer())
    {
        return false;
    }
    const float Scale = static_cast<float>(ViewportSize.Y / 1080.0);
    TSharedRef<SWidget> SlateRoot = ClockPanel->TakeWidget();
    SlateRoot->SlatePrepass(Scale);
    const FGeometry RootGeom = FGeometry::MakeRoot(ViewportSize / Scale, FSlateLayoutTransform(Scale));

    TMap<const SWidget*, FSlateRect> Rects;
    CollectLayoutRects(SlateRoot, RootGeom, Rects);

    const TSharedPtr<SWidget> SlipCached = ClockPanel->GetSlipContainer()->GetCachedWidget();
    const FSlateRect* SlipRect = SlipCached.IsValid() ? Rects.Find(SlipCached.Get()) : nullptr;
    if (!SlipRect)
    {
        return false;
    }

    for (const UTextBlock* Block : ClockPanel->GetAllTextBlocks())
    {
        if (!Block)
        {
            continue;
        }
        const TSharedPtr<SWidget> BlockCached = Block->GetCachedWidget();
        const FSlateRect* TextRect = BlockCached.IsValid() ? Rects.Find(BlockCached.Get()) : nullptr;
        if (!TextRect)
        {
            return false;
        }
        if (TextRect->Left < SlipRect->Left - 1.5f || TextRect->Top < SlipRect->Top - 1.5f ||
            TextRect->Right > SlipRect->Right + 1.5f || TextRect->Bottom > SlipRect->Bottom + 1.5f)
        {
            return false;
        }
    }
    return true;
}
} // namespace

// PT-20: ClockPanel layout at 1920x1080 and virtual 2560x1440, pointer blocking, no focus, dial math, capture.
class FPt20ClockPanelRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1, false,
                               true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem();
        UMurimClockPanel* ClockPanel = ShellSub ? ShellSub->GetClockPanelWidget() : nullptr;
        if (!ClockPanel)
        {
            Ctx.AddError(TEXT("PT-20: Missing ClockPanelWidget"));
            return EMurimPlaytestStatus::Failed;
        }

        switch (StepIndex)
        {
            case 0:
            {
                if (StepFrames < 3)
                {
                    return EMurimPlaytestStatus::Running;
                }
                const FMurimClockPanelSnapshot Snap = Ctx.GetClockPanelSnapshot();
                Ctx.ExpectTrue(Snap.bVisible, TEXT("PT-20: ClockPanel visible"));
                Ctx.ExpectTrue(Snap.DateString == TEXT("Year 1 \u00B7 Spring \u00B7 Day 1"),
                               TEXT("PT-20: DateString == Year 1 · Spring · Day 1"));
                Ctx.ExpectTrue(Snap.StateString == TEXT("Ordinary"), TEXT("PT-20: StateString == Ordinary"));
                Ctx.ExpectTrue(Snap.HintString == TEXT("F1 \u00B7 Controls"),
                               TEXT("PT-20: HintString == F1 · Controls"));
                Ctx.ExpectTrue(!Snap.bSupportsKeyboardFocus && !Snap.bAnyButtonFocusable,
                               TEXT("PT-20: 0 keyboard focus on ClockPanel buttons"));
                Ctx.ExpectTrue(!Snap.bAnyTextOutOfSlipBounds,
                               TEXT("PT-20: 0 text truncation/clipping at live resolution"));
                Ctx.ExpectTrue(CheckClockPanelTextWithinSlipAtResolution(ClockPanel, FVector2D(2560.0, 1440.0)),
                               TEXT("PT-20: 0 text truncation/clipping at virtual 2560x1440 (DPI 1.333)"));

                // Verify dial horizon/radius alignment within 1 px.
                const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                bool bExpectedSun = true;
                FVector2D ExpectedDial = FVector2D::ZeroVector;
                UMurimClockPanel::ComputeDialMarkerState(W.Date.TickOfDay, bExpectedSun, ExpectedDial);
                Ctx.ExpectTrue(Snap.bSunMarkerVisible == bExpectedSun, TEXT("PT-20: Dial sun marker active"));
                Ctx.ExpectTrue(FVector2D::Distance(Snap.DialMarkerCenter, ExpectedDial) <= 1.0,
                               TEXT("PT-20: Dial marker center aligned within 1 px"));
                const double Radius = FVector2D::Distance(
                    Snap.DialMarkerCenter, FVector2D(UMurimClockPanel::DialCenterX, UMurimClockPanel::DialCenterY));
                Ctx.ExpectNear(Radius, UMurimClockPanel::DialRadius, 1.0,
                               TEXT("PT-20: Dial marker radius == 30 px"));

                // Move cursor onto ClockPanel top edge and inject wheel + MMB drag.
                CamBeforeHover = Ctx.GetCameraRigSnapshot();
                const FVector2D TopCenter(Snap.SlipBounds.GetCenter().X, Snap.SlipBounds.Min.Y + 4.0f);
                Ctx.SetSimulatedCursorPosition(TopCenter);
                Ctx.InjectWheelNotches(3.0f);
                Ctx.InjectKeyInput(EKeys::MiddleMouseButton, true);
                AdvanceStep(1);
                break;
            }
            case 1:
                if (StepFrames >= 2)
                {
                    Ctx.InjectOrbitRawMouseDelta(FVector2D(100.0, 50.0));
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepElapsedS >= 0.4)
                {
                    Ctx.InjectKeyInput(EKeys::MiddleMouseButton, false);
                    CenterSimulatedCursor(Ctx);

                    const FMurimCameraRigSnapshot CamAfter = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear((CamAfter.Focus - CamBeforeHover.Focus).Size(), 0.0, 0.5,
                                   TEXT("PT-20: 0 cm edge-pan over ClockPanel"));
                    Ctx.ExpectNear(CamAfter.ArmCm, CamBeforeHover.ArmCm, 0.5,
                                   TEXT("PT-20: 0 zoom over ClockPanel"));
                    Ctx.ExpectTrue(AngleDiffDeg(CamAfter.YawDeg, CamBeforeHover.YawDeg) < 0.1 &&
                                       FMath::Abs(CamAfter.TiltOffsetDeg - CamBeforeHover.TiltOffsetDeg) < 0.1,
                                   TEXT("PT-20: 0 orbit/tilt over ClockPanel"));

                    // Inject Tab, Up, Down and confirm zero widget focus.
                    TapKey(Ctx, EKeys::Tab);
                    TapKey(Ctx, EKeys::Up);
                    TapKey(Ctx, EKeys::Down);
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepFrames >= 3)
                {
                    if (FSlateApplication::IsInitialized())
                    {
                        const TSharedPtr<SWidget> Focused = FSlateApplication::Get().GetKeyboardFocusedWidget();
                        const TSharedPtr<SWidget> ClockRoot = ClockPanel->GetCachedWidget();
                        bool bFocusInClock = false;
                        if (Focused.IsValid() && ClockRoot.IsValid())
                        {
                            for (TSharedPtr<SWidget> Cursor = Focused; Cursor.IsValid(); Cursor = Cursor->GetParentWidget())
                            {
                                if (Cursor == ClockRoot)
                                {
                                    bFocusInClock = true;
                                    break;
                                }
                            }
                        }
                        Ctx.ExpectTrue(!bFocusInClock, TEXT("PT-20: Tab/Up/Down give 0 keyboard focus to ClockPanel"));
                    }
                    // Restore paused Clear Day pose before capture so screenshot is deterministic.
                    FMurimCameraPoseSpec Pose;
                    SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0,
                                                       0, 1, 1, true, true);
                    AdvanceStep(4);
                }
                break;
            case 4:
                if (StepFrames >= 16 && StepElapsedS >= 0.8)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-20_ClockPanel")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-20: %s clean"), *CaptureName));
        return true;
    }

private:
    FMurimCameraRigSnapshot CamBeforeHover;
};

// PT-21: Key-reference panel (F1 open, no ClockPanel overlap, clock keeps running, W pans while wheel/MMB blocked, Esc closes).
class FPt21KeyReferenceRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0:
                if (StepFrames >= 2)
                {
                    TickAtOpen = Ctx.GetWorldStateSnapshot().Tick;
                    TapKey(Ctx, EKeys::F1);
                    RestoreLitViewMode(Ctx);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepFrames >= 3)
                {
                    RestoreLitViewMode(Ctx);
                    const FMurimKeyRefSnapshot KeyRef = Ctx.GetKeyRefSnapshot();
                    const FMurimClockPanelSnapshot Clock = Ctx.GetClockPanelSnapshot();
                    Ctx.ExpectTrue(KeyRef.bVisible, TEXT("PT-21: KeyRef visible after F1"));
                    Ctx.ExpectTrue(KeyRef.HeadingCount == 3 && KeyRef.RowCount == 16,
                                   TEXT("PT-21: KeyRef has 3 headings and 16 rows"));
                    Ctx.ExpectTrue(!KeyRef.bHasScrollBox, TEXT("PT-21: KeyRef has no scrollbar"));
                    Ctx.ExpectTrue(!KeyRef.bSupportsKeyboardFocus, TEXT("PT-21: KeyRef non-focusable"));
                    Ctx.ExpectTrue(!KeyRef.SheetBounds.Intersect(Clock.SlipBounds),
                                   TEXT("PT-21: KeyRef and ClockPanel have 0 px intersection"));

                    // Hover KeyRef, hold W, inject wheel and middle-drag.
                    CamStart = Ctx.GetCameraRigSnapshot();
                    Ctx.SetSimulatedCursorPosition(KeyRef.SheetBounds.GetCenter());
                    Ctx.InjectKeyInput(EKeys::W, true);
                    Ctx.InjectWheelNotches(4.0f);
                    Ctx.InjectKeyInput(EKeys::MiddleMouseButton, true);
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepFrames >= 2)
                {
                    Ctx.InjectOrbitRawMouseDelta(FVector2D(120.0, 60.0));
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepElapsedS >= 0.45)
                {
                    Ctx.InjectKeyInput(EKeys::W, false);
                    Ctx.InjectKeyInput(EKeys::MiddleMouseButton, false);
                    CenterSimulatedCursor(Ctx);

                    const FMurimCameraRigSnapshot CamAfter = Ctx.GetCameraRigSnapshot();
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(W.Tick > TickAtOpen, TEXT("PT-21: Clock keeps advancing while KeyRef is open"));
                    Ctx.ExpectTrue(CamAfter.Focus.X > CamStart.Focus.X + 500.0,
                                   TEXT("PT-21: W pans while pointer hovers KeyRef"));
                    Ctx.ExpectNear(CamAfter.ArmCm, CamStart.ArmCm, 0.5,
                                   TEXT("PT-21: Wheel over KeyRef changes nothing"));
                    Ctx.ExpectTrue(AngleDiffDeg(CamAfter.YawDeg, CamStart.YawDeg) < 0.1 &&
                                       FMath::Abs(CamAfter.TiltOffsetDeg - CamStart.TiltOffsetDeg) < 0.1,
                                   TEXT("PT-21: Middle-drag over KeyRef changes nothing"));

                    // Reset camera to Home paused for deterministic KeyRef capture.
                    FMurimCameraPoseSpec Pose;
                    SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0,
                                                       0, 1, 1, true, true);
                    AdvanceStep(4);
                }
                break;
            case 4:
                if (StepFrames >= 4)
                {
                    RestoreLitViewMode(Ctx);
                    if (!BeginCapture(Ctx, TEXT("PT-21_KeyRef")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            case 5: // Esc closes KeyRef without opening EscMenu
                TapKey(Ctx, EKeys::Escape);
                AdvanceStep(6);
                break;
            case 6:
                if (StepFrames >= 2)
                {
                    Ctx.ExpectTrue(!Ctx.GetKeyRefSnapshot().bVisible, TEXT("PT-21: Esc closes KeyRef"));
                    Ctx.ExpectTrue(!Ctx.GetEscMenuSnapshot().bVisible,
                                   TEXT("PT-21: Esc closing KeyRef does not open EscMenu"));
                    // Also verify F1 toggle opens and closes cleanly.
                    TapKey(Ctx, EKeys::F1);
                    RestoreLitViewMode(Ctx);
                    AdvanceStep(7);
                }
                break;
            case 7:
                if (StepFrames >= 2)
                {
                    RestoreLitViewMode(Ctx);
                    Ctx.ExpectTrue(Ctx.GetKeyRefSnapshot().bVisible, TEXT("PT-21: F1 reopens KeyRef"));
                    TapKey(Ctx, EKeys::F1);
                    RestoreLitViewMode(Ctx);
                    AdvanceStep(8);
                }
                break;
            case 8:
                if (StepFrames >= 2)
                {
                    RestoreLitViewMode(Ctx);
                    Ctx.ExpectTrue(!Ctx.GetKeyRefSnapshot().bVisible, TEXT("PT-21: F1 closes KeyRef"));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                RestoreLitViewMode(Ctx);
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-21: %s clean"), *CaptureName));
        return true;
    }

private:
    int64 TickAtOpen = 0;
    FMurimCameraRigSnapshot CamStart;
};

// PT-22 (final scenario of Pass 1): EscMenu open, veil/buttons, input blocking, Resume/Esc restore, Quit exit == 0.
class FPt22EscMenuRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        RestoreLitViewMode(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem();
        if (!ShellSub)
        {
            return EMurimPlaytestStatus::Failed;
        }

        switch (StepIndex)
        {
            case 0:
                if (StepFrames >= 3)
                {
                    TapKey(Ctx, EKeys::Escape);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepFrames >= 3)
                {
                    const FMurimEscMenuSnapshot Menu = Ctx.GetEscMenuSnapshot();
                    const FMurimClockPanelSnapshot Clock = Ctx.GetClockPanelSnapshot();
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(Menu.bVisible && Menu.bVeilVisible, TEXT("PT-22: EscMenu and veil visible"));
                    Ctx.ExpectNear(Menu.VeilAlpha, 0.5, 0.05, TEXT("PT-22: Veil alpha == 0.5"));
                    Ctx.ExpectTrue(Menu.ButtonCount == 2 && Menu.bResumeButtonValid && Menu.bQuitButtonValid,
                                   TEXT("PT-22: Resume and Quit buttons present"));
                    Ctx.ExpectTrue(!Menu.bSupportsKeyboardFocus && !Menu.bAnyButtonFocusable,
                                   TEXT("PT-22: EscMenu buttons non-focusable"));
                    Ctx.ExpectTrue(EnumHasAnyFlags(W.Holds, Murim::EHold::Menu) && !W.bRunning,
                                   TEXT("PT-22: Menu hold pauses clock"));
                    Ctx.ExpectTrue(Clock.StateString == TEXT("Paused \u00B7 Fast"),
                                   FString::Printf(TEXT("PT-22: ClockPanel reads Paused · Fast (%s)"),
                                                   *Clock.StateString));

                    // Attempt W, Wheel, 1, F1, and ClockPanel click behind veil.
                    MenuCam = Ctx.GetCameraRigSnapshot();
                    MenuTick = W.Tick;
                    Ctx.InjectKeyInput(EKeys::W, true);
                    Ctx.InjectWheelNotches(3.0f);
                    TapKey(Ctx, EKeys::One);
                    TapKey(Ctx, EKeys::F1);
                    Ctx.ExpectTrue(!Ctx.SimulateWidgetClick(TEXT("Ordinary")),
                                   TEXT("PT-22: ClockPanel click blocked behind EscMenu veil"));
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepElapsedS >= 0.35)
                {
                    Ctx.InjectKeyInput(EKeys::W, false);
                    const FMurimCameraRigSnapshot CamAfter = Ctx.GetCameraRigSnapshot();
                    const FMurimWorldStateSnapshot WAfter = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectNear((CamAfter.Focus - MenuCam.Focus).Size(), 0.0, 0.5,
                                   TEXT("PT-22: W blocked behind EscMenu"));
                    Ctx.ExpectNear(CamAfter.ArmCm, MenuCam.ArmCm, 0.5, TEXT("PT-22: Wheel blocked behind EscMenu"));
                    Ctx.ExpectTrue(WAfter.Tick == MenuTick && WAfter.Speed == Murim::EClockSpeed::Fast,
                                   TEXT("PT-22: Speed key 1 blocked behind EscMenu"));
                    Ctx.ExpectTrue(!Ctx.GetKeyRefSnapshot().bVisible, TEXT("PT-22: F1 blocked behind EscMenu"));
                    if (!BeginCapture(Ctx, TEXT("PT-22_EscMenu")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            case 3: // Second Esc resumes running Fast
                TapKey(Ctx, EKeys::Escape);
                AdvanceStep(4);
                break;
            case 4:
                if (StepFrames >= 3)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(!Ctx.GetEscMenuSnapshot().bVisible, TEXT("PT-22: Second Esc closes menu"));
                    Ctx.ExpectTrue(W.bRunning && W.Speed == Murim::EClockSpeed::Fast,
                                   TEXT("PT-22: Restored running Fast after Esc resume"));

                    // Repeat starting from user-paused state
                    TapKey(Ctx, EKeys::SpaceBar);
                    AdvanceStep(5);
                }
                break;
            case 5:
                if (StepFrames >= 2)
                {
                    Ctx.ExpectTrue(Ctx.GetWorldStateSnapshot().bUserPaused, TEXT("PT-22: User paused before Esc"));
                    TapKey(Ctx, EKeys::Escape);
                    AdvanceStep(6);
                }
                break;
            case 6:
                if (StepFrames >= 2)
                {
                    Ctx.ExpectTrue(Ctx.GetEscMenuSnapshot().bVisible, TEXT("PT-22: EscMenu opened from user pause"));
                    TapKey(Ctx, EKeys::Escape);
                    AdvanceStep(7);
                }
                break;
            case 7:
                if (StepFrames >= 2)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(!Ctx.GetEscMenuSnapshot().bVisible && W.bUserPaused && !W.bRunning,
                                   TEXT("PT-22: Esc resume preserves prior user-paused state"));

                    // Open EscMenu and click Quit (handled cleanly via NotifyQuitRequestedByScenario so Gauntlet EndTest(0) runs).
                    TapKey(Ctx, EKeys::Escape);
                    AdvanceStep(8);
                }
                break;
            case 8:
                if (StepFrames >= 2)
                {
                    bool bQuitCallbackFired = false;
                    ShellSub->SetExitCallbackForTest([&bQuitCallbackFired]() { bQuitCallbackFired = true; });
                    Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Quit")), TEXT("PT-22: Clicked Quit button"));
                    Ctx.ExpectTrue(bQuitCallbackFired && ShellSub->WasExitRequested(),
                                   TEXT("PT-22: Quit triggered immediate exit request"));
                    ShellSub->SetExitCallbackForTest(nullptr);
                    Ctx.NotifyQuitRequestedByScenario();
                    ShellSub->ResumeFromMenu();
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-22: %s clean"), *CaptureName));
        return true;
    }

private:
    FMurimCameraRigSnapshot MenuCam;
    int64 MenuTick = 0;
};

// PT-23: Window deactivation/reactivation (Unfocused hold, input flush, 0 stuck camera velocity).
class FPt23WindowFocusLossRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0:
                Ctx.InjectKeyInput(EKeys::W, true);
                Ctx.InjectKeyInput(EKeys::LeftShift, true);
                Ctx.SetOrbitHeld(true);
                Ctx.InjectOrbitRawMouseDelta(FVector2D(30.0, 0.0));
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 0.35)
                {
                    Ctx.ExpectTrue(Ctx.GetCameraRigSnapshot().PanVelocity.Size() > 100.0,
                                   TEXT("PT-23: Camera panning before focus loss"));
                    Ctx.SimulateWindowFocusChange(false);
                    TickAtDeactivate = Ctx.GetWorldStateSnapshot().Tick;
                    AdvanceStep(2);
                }
                break;
            case 2: // Hold deactivated 2.0 s
                if (StepElapsedS >= 2.0)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(EnumHasAnyFlags(W.Holds, Murim::EHold::Unfocused) && !W.bRunning,
                                   TEXT("PT-23: Unfocused hold active during deactivation"));
                    Ctx.ExpectTrue(W.Tick == TickAtDeactivate, TEXT("PT-23: 0 ticks advance while unfocused"));

                    Ctx.SimulateWindowFocusChange(true);
                    FocusOnReturn = Ctx.GetCameraRigSnapshot().Focus;
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepElapsedS >= 0.3)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    const FMurimCameraRigSnapshot Cam = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(!EnumHasAnyFlags(W.Holds, Murim::EHold::Unfocused) && W.bRunning &&
                                       W.Speed == Murim::EClockSpeed::Fast,
                                   TEXT("PT-23: Reactivation restores Fast running state"));
                    Ctx.ExpectTrue(Cam.PanVelocity.Size() < 1.0 && (Cam.Focus - FocusOnReturn).Size() < 1.0,
                                   TEXT("PT-23: 0 cm stuck camera velocity on reactivation"));
                    ReleaseAllMovementKeys(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    int64 TickAtDeactivate = 0;
    FVector2D FocusOnReturn = FVector2D::ZeroVector;
};

// PT-24: Borderless fullscreen, cursor LockAlways, and appearance-only clicks across valley.
class FPt24DisplayAndAppearanceOnlyRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem();
        UWorld* World = Ctx.GetWorld();
        if (!ShellSub || !World)
        {
            return EMurimPlaytestStatus::Failed;
        }

        switch (StepIndex)
        {
            case 0:
            {
                Ctx.ExpectTrue(ShellSub->GetAppliedWindowMode() == EWindowMode::WindowedFullscreen,
                               TEXT("PT-24: AppliedWindowMode == WindowedFullscreen"));
                if (UGameViewportClient* Viewport = World->GetGameViewport())
                {
                    Ctx.ExpectTrue(Viewport->GetMouseLockMode() == EMouseLockMode::LockAlways,
                                   TEXT("PT-24: Mouse lock mode == LockAlways"));
                    if (TSharedPtr<SWindow> Window = Viewport->GetWindow())
                    {
                        Ctx.ExpectTrue(Window->GetWindowMode() == EWindowMode::WindowedFullscreen,
                                       TEXT("PT-24: OS SWindow mode == WindowedFullscreen"));
                    }
                }
                BeforeClock = Ctx.GetClockPanelSnapshot();
                ClickIdx = 0;
                AdvanceStep(1);
                break;
            }
            case 1:
            {
                const FIntPoint View = GetLiveViewportSize(Ctx);
                const double W = static_cast<double>(View.X);
                const double H = static_cast<double>(View.Y);
                const FVector2D ClickPts[4] = {
                    FVector2D(W * 0.5, H * 0.5),
                    FVector2D(W * 0.3, H * 0.55),
                    FVector2D(W * 0.7, H * 0.65),
                    FVector2D(W * 0.5, H * 0.75),
                };
                if (ClickIdx >= 4)
                {
                    const FMurimClockPanelSnapshot AfterClock = Ctx.GetClockPanelSnapshot();
                    Ctx.ExpectTrue(AfterClock.bVisible && !Ctx.GetKeyRefSnapshot().bVisible &&
                                       !Ctx.GetEscMenuSnapshot().bVisible,
                                   TEXT("PT-24: Left/right clicks cause 0 UI/selection changes"));
                    Ctx.ExpectTrue(AfterClock.WeatherString == BeforeClock.WeatherString,
                                   TEXT("PT-24: ClockPanel state unaffected by viewport clicks"));
                    CenterSimulatedCursor(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                Ctx.SetSimulatedCursorPosition(ClickPts[ClickIdx]);
                TapKey(Ctx, EKeys::LeftMouseButton);
                TapKey(Ctx, EKeys::RightMouseButton);
                ++ClickIdx;
                break;
            }
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    FMurimClockPanelSnapshot BeforeClock;
    int32 ClickIdx = 0;
};

// PT-25: Fresh-start seed isolation export (orchestrated across 4 launches in Pass 2).
class FPt25FreshStartSeedIsolationRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        CenterSimulatedCursor(Ctx);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        CenterSimulatedCursor(Ctx);
        UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem();
        if (!ShellSub || !ShellSub->IsValleyRevealed())
        {
            if (StepElapsedS > 30.0)
            {
                Ctx.AddError(TEXT("PT-25: Timed out waiting for Boot -> HomeValley reveal"));
                return EMurimPlaytestStatus::Failed;
            }
            return EMurimPlaytestStatus::Running;
        }

        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
        const FMurimCameraRigSnapshot Cam = Ctx.GetCameraRigSnapshot();

        Ctx.ExpectTrue(W.Date.Year == 1 && W.Date.Season == Murim::ESeason::Spring && W.Date.Day == 1,
                       TEXT("PT-25: Fresh launch starts on Year 1 Spring Day 1"));
        Ctx.ExpectTrue(W.Weather.Current == Murim::EWeather::Clear,
                       TEXT("PT-25: Fresh launch starts in Clear weather"));
        Ctx.ExpectTrue(W.Speed == Murim::EClockSpeed::Ordinary, TEXT("PT-25: Fresh launch starts at Ordinary speed"));
        Ctx.ExpectNear(Cam.Focus.X, -22000.0, 5.0, TEXT("PT-25: Starting Focus.X"));
        Ctx.ExpectNear(Cam.ArmCm, 30000.0, 5.0, TEXT("PT-25: Starting ArmCm"));

        TArray<FString> SaveFiles;
        const FString SaveDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"));
        IFileManager::Get().FindFilesRecursive(SaveFiles, *SaveDir, TEXT("*.sav"), true, false);
        Ctx.ExpectTrue(SaveFiles.Num() == 0,
                       FString::Printf(TEXT("PT-25: Zero save files on disk (actual=%d)"), SaveFiles.Num()));

        const FString OutFile = FString::Printf(TEXT("pt25_%s.json"), *Ctx.GetRunTag());
        Ctx.ExpectTrue(Ctx.ExportSeedScheduleJson(OutFile), TEXT("PT-25: Exported 30-day schedule JSON"));
        return EMurimPlaytestStatus::Passed;
    }
};

// PT-26: Silence (0 audio emitters/cues/sounds), 60 s scripted gameplay, 0 Error/Fatal/Ensure, LogMurim privacy audit.
class FPt26SilenceAndLogPrivacyRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);

        int32 AudioCompCount = 0;
        for (TObjectIterator<UAudioComponent> It; It; ++It)
        {
            if (const UAudioComponent* AC = *It)
            {
                if (!AC->IsTemplate() && IsValid(AC) && (AC->GetWorld() == Ctx.GetWorld() || AC->IsPlaying()))
                {
                    ++AudioCompCount;
                }
            }
        }
        int32 SoundAssetCount = 0;
        for (TObjectIterator<USoundBase> It; It; ++It)
        {
            if (const USoundBase* Snd = *It)
            {
                if (!Snd->IsTemplate() && IsValid(Snd) && Snd->GetOutermost() &&
                    Snd->GetOutermost()->GetName().StartsWith(TEXT("/Game/")))
                {
                    ++SoundAssetCount;
                }
            }
        }
        StartErrorCount = Ctx.GetCapturedErrorCount();
        StartEnsureCount = Ctx.GetCapturedEnsureCount();
        Ctx.ExpectTrue(AudioCompCount == 0,
                       FString::Printf(TEXT("PT-26: Zero UAudioComponents (actual=%d)"), AudioCompCount));
        Ctx.ExpectTrue(SoundAssetCount == 0,
                       FString::Printf(TEXT("PT-26: Zero project USoundBase/cue/wave objects (actual=%d)"),
                                       SoundAssetCount));

        PhaseIdx = 0;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        // 60 s scripted gameplay tour (6 x 10 s legs across movement, speeds, and weathers).
        const int32 TargetPhase = FMath::Clamp(FMath::FloorToInt32(StepElapsedS / 10.0), 0, 5);
        if (TargetPhase != PhaseIdx || StepFrames == 1)
        {
            PhaseIdx = TargetPhase;
            ReleaseAllMovementKeys(Ctx);
            UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem();
            switch (PhaseIdx)
            {
                case 0:
                    Ctx.InjectKeyInput(EKeys::W, true);
                    break;
                case 1:
                    Ctx.InjectKeyInput(EKeys::E, true);
                    if (WorldSub)
                    {
                        WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
                        WorldSub->DevSetWeather(Murim::EWeather::Rain);
                    }
                    break;
                case 2:
                    Ctx.InjectKeyInput(EKeys::A, true);
                    Ctx.InjectWheelNotches(-3.0f);
                    break;
                case 3:
                    Ctx.InjectKeyInput(EKeys::S, true);
                    if (WorldSub)
                    {
                        WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
                        WorldSub->DevSetWeather(Murim::EWeather::Mist);
                    }
                    break;
                case 4:
                    Ctx.InjectKeyInput(EKeys::Q, true);
                    Ctx.InjectWheelNotches(3.0f);
                    break;
                default:
                    TapKey(Ctx, EKeys::Home);
                    if (WorldSub)
                    {
                        WorldSub->DevSetWeather(Murim::EWeather::Clear);
                    }
                    break;
            }
        }

        if (StepElapsedS >= 60.0)
        {
            ReleaseAllMovementKeys(Ctx);
            AuditLogsAndPrivacy(Ctx, StartErrorCount, StartEnsureCount);
            return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    static void AuditLogsAndPrivacy(FMurimPlaytestContext& Ctx, int32 BaselineErrors, int32 BaselineEnsures)
    {
        const int32 NewErrors = FMath::Max(0, Ctx.GetCapturedErrorCount() - BaselineErrors);
        const int32 NewEnsures = FMath::Max(0, Ctx.GetCapturedEnsureCount() - BaselineEnsures);
        Ctx.ExpectTrue(NewErrors == 0,
                       FString::Printf(TEXT("PT-26: Zero Error/Fatal log lines during 60s tour (actual=%d)"),
                                       NewErrors));
        Ctx.ExpectTrue(NewEnsures == 0,
                       FString::Printf(TEXT("PT-26: Zero Ensure log lines during 60s tour (actual=%d)"), NewEnsures));

        const FString UserName = FString(FPlatformProcess::UserName(false));
        const FString ComputerName = FString(FPlatformProcess::ComputerName());
        const FString DeviceId = FPlatformMisc::GetDeviceId();

        int32 PrivacyViolations = 0;
        for (const FString& Line : Ctx.GetCapturedMurimLogs())
        {
            const bool bHasDrivePath = Line.Contains(TEXT(":\\")) || Line.Contains(TEXT(":/")) ||
                                       Line.Contains(TEXT("/Users/")) || Line.Contains(TEXT("/home/")) ||
                                       Line.Contains(TEXT("AppData"));
            const bool bHasUser = (UserName.Len() >= 3) && Line.Contains(UserName, ESearchCase::IgnoreCase);
            const bool bHasHost = (ComputerName.Len() >= 3) && Line.Contains(ComputerName, ESearchCase::IgnoreCase);
            const bool bHasDevice = (DeviceId.Len() >= 4) && Line.Contains(DeviceId, ESearchCase::IgnoreCase);
            if (bHasDrivePath || bHasUser || bHasHost || bHasDevice)
            {
                ++PrivacyViolations;
            }
        }
        Ctx.ExpectTrue(PrivacyViolations == 0,
                       FString::Printf(TEXT("PT-26: Zero local paths/usernames/hostnames/device IDs in LogMurim (%d)"),
                                       PrivacyViolations));
    }

    int32 PhaseIdx = 0;
    int32 StartErrorCount = 0;
    int32 StartEnsureCount = 0;
};
} // namespace MurimPlaytest

REGISTER_MURIM_PLAYTEST(TEXT("PT-20"), TEXT("Murim.Playtest.PT20_ClockPanel"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 30, false,
                        []() { return MakeShared<MurimPlaytest::FPt20ClockPanelRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-21"), TEXT("Murim.Playtest.PT21_KeyReference"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 31, false,
                        []() { return MakeShared<MurimPlaytest::FPt21KeyReferenceRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-23"), TEXT("Murim.Playtest.PT23_WindowFocusLoss"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 32, false,
                        []() { return MakeShared<MurimPlaytest::FPt23WindowFocusLossRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-24"), TEXT("Murim.Playtest.PT24_DisplayAndAppearanceOnly"),
                        EMurimPlaytestKind::Assert, EMurimPlaytestPass::Pass1_Main, 33, false,
                        []() { return MakeShared<MurimPlaytest::FPt24DisplayAndAppearanceOnlyRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-25"), TEXT("Murim.Playtest.PT25_FreshStartSeedIsolation"),
                        EMurimPlaytestKind::Assert, EMurimPlaytestPass::Pass2_SeedIsolation, 25, true,
                        []() { return MakeShared<MurimPlaytest::FPt25FreshStartSeedIsolationRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-26"), TEXT("Murim.Playtest.PT26_SilenceAndLogPrivacy"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 34, false,
                        []() { return MakeShared<MurimPlaytest::FPt26SilenceAndLogPrivacyRunner>(); });

// PT-22 is executed as the final scenario of Pass 1 and triggers Quit cleanly (exit == 0).
REGISTER_MURIM_PLAYTEST(TEXT("PT-22"), TEXT("Murim.Playtest.PT22_EscMenu"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 99, false,
                        []() { return MakeShared<MurimPlaytest::FPt22EscMenuRunner>(); });

#endif // !UE_BUILD_SHIPPING
