#include "UI/MurimLotusGuard.h"
#include "Brushes/SlateImageBrush.h"
#include "Components/Border.h"
#include "Core/MurimGameMode.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "UI/MurimHudBarWidget.h"

void FMurimLotusGuard::Sync(const AMurimHeroCharacter& Hero, UMurimCultivationSubsystem* Cultivation,
                            float DeltaSeconds)
{
	Health = Hero.GetHealth() / AMurimHeroCharacter::MaxHealth;
	ReadyTrial.Reset();
	bFatigued = false;
	bool bQuiet = Health >= 1.0f && Hero.GetVelocity().SizeSquared2D() > 1.0;
	if (Cultivation)
	{
		const FMurimCultivationModel& Model = Cultivation->GetModel();
		bFatigued = Model.GetFatigue() >= EMurimBodyFatigue::Labored;
		bQuiet &= Cultivation->GetActivity() != EMurimCultivationActivity::Combat;
		for (int32 Index = 0; Index < UE_ARRAY_COUNT(Reserves); ++Index)
		{
			const auto Path = static_cast<EMurimCultivationPath>(Index);
			const double Capacity = Model.GetReserveCapacity(Path);
			TOptional<float> Fraction;
			if (Capacity > 0.0)
			{
				Fraction = static_cast<float>(FMath::Clamp(Model.GetReserve(Path) / Capacity, 0.0, 1.0));
			}
			bQuiet &= Fraction == Reserves[Index] && Model.GetDrainPerHour(Path) == 0.0;
			Reserves[Index] = Fraction;
			if (!ReadyTrial && Model.GetRank(Path).IsAtThreshold() &&
			    Model.PreviewBreakthrough(Path, Cultivation->GetSurroundings()).CanBegin())
			{
				ReadyTrial = Path;
			}
		}
	}
	else
	{
		for (TOptional<float>& Reserve : Reserves)
		{
			Reserve.Reset();
		}
	}

	// Keep warnings and lost health in sight. Fade only during uninterrupted calm travel.
	QuietTravelSeconds = bQuiet && !bFatigued && !ReadyTrial ? QuietTravelSeconds + DeltaSeconds : 0.0f;
	Opacity = FMath::Clamp((5.0f - QuietTravelSeconds) / 0.5f, 0.0f, 1.0f);
}

void UMurimHudBarWidget::SyncPlayerHud(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	const AMurimGameMode* Mode = World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
	const bool bHero = Mode && Mode->IsHeroActive();
	if (HudBarBorder)
	{
		HudBarBorder->SetVisibility(bHero ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);
	}
	if (!bHero)
	{
		Guard.Reset();
		return;
	}
	if (!Guard)
	{
		Guard.Emplace();
	}
	Guard->Sync(*Mode->GetHero(), World->GetSubsystem<UMurimCultivationSubsystem>(), DeltaSeconds);
}

void UMurimHudBarWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	SyncPlayerHud(InDeltaTime);
}

namespace
{
FSlateVectorImageBrush GuardBrush(const TCHAR* File, float Width, float Height)
{
	return FSlateVectorImageBrush(FPaths::ProjectContentDir() / TEXT("Data/LotusGuard") / File,
	                              FVector2f(Width, Height));
}

struct FLotusBrushes
{
	FSlateVectorImageBrush Disc = GuardBrush(TEXT("Disc.svg"), 96, 114);
	FSlateVectorImageBrush Petal = GuardBrush(TEXT("Petal.svg"), 76, 76);
	FSlateVectorImageBrush Silk = GuardBrush(TEXT("Silk.svg"), 160, 12);
	FSlateVectorImageBrush Notice = GuardBrush(TEXT("Notice.svg"), 244, 38);
	FSlateVectorImageBrush Tracks[3] = {GuardBrush(TEXT("Blood.svg"), 218, 22),
	                                    GuardBrush(TEXT("Essence.svg"), 218, 22),
	                                    GuardBrush(TEXT("Soul.svg"), 218, 22)};
};

const FLotusBrushes& GetLotusBrushes()
{
	static const FLotusBrushes Brushes;
	return Brushes;
}

void DrawLotusHealth(const FMurimLotusGuard& State, const FGeometry& Geometry, FSlateWindowElementList& Elements,
                     int32 Layer, const FLinearColor& Tint)
{
	const FLotusBrushes& Brushes = GetLotusBrushes();
	constexpr auto Effect = ESlateDrawEffect::NoPixelSnapping;
	const FVector2f Center(48, 48);
	const FPaintGeometry PetalBox =
	    Geometry.ToPaintGeometry(FVector2f(76, 76), FSlateLayoutTransform(FVector2f(10, 10)));
	FSlateDrawElement::MakeBox(Elements, Layer, Geometry.ToPaintGeometry(FVector2f(96, 114), FSlateLayoutTransform()),
	                           &Brushes.Disc, Effect, Tint);
	for (int32 Index = 0; Index < 8; ++Index)
	{
		FLinearColor Light = Tint;
		Light.A *= State.PetalLight(Index);
		FSlateDrawElement::MakeRotatedBox(Elements, Layer + 1, PetalBox, &Brushes.Petal, Effect,
		                                  (Index + 0.5f) * UE_PI / 4.0f, TOptional<FVector2f>(),
		                                  FSlateDrawElement::RelativeToElement, Light);
	}
	if (State.Health > 0.0f)
	{
		const int32 Steps = FMath::CeilToInt(96.0f * State.Health);
		TArray<FVector2f> Points;
		Points.Reserve(Steps + 1);
		for (int32 Step = 0; Step <= Steps; ++Step)
		{
			const float Angle = 2.0f * UE_PI * State.Health * Step / Steps;
			Points.Add(Center + FVector2f(FMath::Sin(Angle), -FMath::Cos(Angle)) * 41.0f);
		}
		FSlateDrawElement::MakeLines(Elements, Layer + 1, Geometry.ToPaintGeometry(), MoveTemp(Points), Effect,
		                             Tint * FLinearColor::FromSRGBColor(FColor(255, 246, 216)), true, 4.0f);
	}
}

void DrawLotusReserves(const FMurimLotusGuard& State, const FGeometry& Geometry, FSlateWindowElementList& Elements,
                       int32 Layer, const FLinearColor& Tint)
{
	const FLotusBrushes& Brushes = GetLotusBrushes();
	static const FColor Colors[] = {FColor(255, 54, 55), FColor(40, 145, 255), FColor(175, 75, 255)};
	int32 Count = 0;
	for (const TOptional<float>& Reserve : State.Reserves)
	{
		Count += Reserve.IsSet() ? 1 : 0;
	}
	float Y = 48.0f - (Count - 1) * 11.5f;
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(State.Reserves); ++Index)
	{
		if (!State.Reserves[Index])
		{
			continue;
		}
		const auto Track = Geometry.ToPaintGeometry(FVector2f(218, 22), FSlateLayoutTransform(FVector2f(72, Y - 11)));
		FSlateDrawElement::MakeBox(Elements, Layer, Track, &Brushes.Tracks[Index], ESlateDrawEffect::NoPixelSnapping,
		                           Tint);

		// Clip a fixed-size weave. Resizing the SVG each tick would generate a new atlas entry for each fill level.
		const float End = 115.0f + 153.0f * State.Reserves[Index].GetValue();
		if (End > 115.0f)
		{
			const FVector2f Top(End + 7, Y - 6);
			const FVector2f Bottom(End, Y + 6);
			Elements.PushClip(
			    FSlateClippingZone(Geometry.LocalToAbsolute(FVector2f(122, Y - 6)), Geometry.LocalToAbsolute(Top),
			                       Geometry.LocalToAbsolute(FVector2f(115, Y + 6)), Geometry.LocalToAbsolute(Bottom)));
			const auto Fill =
			    Geometry.ToPaintGeometry(FVector2f(160, 12), FSlateLayoutTransform(FVector2f(115, Y - 6)));
			FSlateDrawElement::MakeBox(Elements, Layer + 1, Fill, &Brushes.Silk, ESlateDrawEffect::NoPixelSnapping,
			                           Tint * FLinearColor::FromSRGBColor(Colors[Index]));
			Elements.PopClip();
			FSlateDrawElement::MakeLines(Elements, Layer + 2, Geometry.ToPaintGeometry(),
			                             TArray<FVector2f>{Top, Bottom}, ESlateDrawEffect::None, Tint, true, 1.6f);
		}
		Y += 23.0f;
	}
}
} // namespace

int32 UMurimHudBarWidget::NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
                                      FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style,
                                      bool bParentEnabled) const
{
	Layer = Super::NativePaint(Args, Geometry, CullingRect, Elements, Layer, Style, bParentEnabled);
	if (!Guard || Guard->Opacity <= 0.0f)
	{
		return Layer;
	}
	const FVector2f Size = Geometry.GetLocalSize();
	const float Scale = FMath::Min(Size.X / 1600.0f, Size.Y / 900.0f);
	const FVector2f Origin(24.0f * Scale, Size.Y - 151.0f * Scale);
	const FGeometry Local = Geometry.MakeChild(FVector2f(294, 114), FSlateLayoutTransform(Scale, Origin));
	FLinearColor Tint = Style.GetColorAndOpacityTint();
	Tint.A *= Guard->Opacity;
	DrawLotusReserves(*Guard, Local, Elements, Layer + 1, Tint);
	DrawLotusHealth(*Guard, Local, Elements, Layer + 4, Tint);
	if (Guard->bFatigued || Guard->ReadyTrial)
	{
		static const TCHAR* Trials[] = {TEXT("Body trial ready"), TEXT("Essence trial ready"),
		                                TEXT("Soul trial ready")};
		const FString Label = Guard->bFatigued ? TEXT("Body fatigued") : Trials[static_cast<int32>(*Guard->ReadyTrial)];
		const FSlateFontInfo Font = StyleHelper->BuildBodyFontInfo(18);
		FSlateDrawElement::MakeBox(Elements, Layer + 6,
		                           Local.ToPaintGeometry(FVector2f(244, 38), FSlateLayoutTransform(FVector2f(0, -46))),
		                           &GetLotusBrushes().Notice, ESlateDrawEffect::None, Tint);
		const auto Mark = [&](FVector2f A, FVector2f B)
		{
			FSlateDrawElement::MakeLines(Elements, Layer + 7, Local.ToPaintGeometry(), TArray<FVector2f>{A, B},
			                             ESlateDrawEffect::None, Tint, true, 2.0f);
		};
		if (Guard->bFatigued)
		{
			Mark({31, -33}, {31, -25});
			Mark({31, -23}, {31, -21});
		}
		else
		{
			Mark({31, -33}, {31, -21});
			Mark({31, -33}, {26, -28});
			Mark({31, -33}, {36, -28});
		}
		FSlateDrawElement::MakeText(
		    Elements, Layer + 7, Local.ToPaintGeometry(FVector2f(190, 32), FSlateLayoutTransform(FVector2f(51, -41))),
		    Label, Font, ESlateDrawEffect::None, Tint);
	}
	return Layer + 7;
}
