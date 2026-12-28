#include "Hero/MurimHeroAnimClips.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameTypes.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"

namespace
{
const TCHAR* const GClipNames[GMurimHeroClipCount] = {TEXT("Idle"),
                                                      TEXT("IdleShift"),
                                                      TEXT("Walk"),
                                                      TEXT("Jog"),
                                                      TEXT("Sprint"),
                                                      TEXT("StairUpWalk"),
                                                      TEXT("StairUpJog"),
                                                      TEXT("StairUpSprint"),
                                                      TEXT("StairDownWalk"),
                                                      TEXT("StairDownJog"),
                                                      TEXT("StairDownSprint"),
                                                      TEXT("JogStart"),
                                                      TEXT("SprintStart"),
                                                      TEXT("JogStopL"),
                                                      TEXT("JogStopR"),
                                                      TEXT("SprintStopL"),
                                                      TEXT("SprintStopR"),
                                                      TEXT("PivotL"),
                                                      TEXT("PivotR"),
                                                      TEXT("TurnL90"),
                                                      TEXT("TurnR90"),
                                                      TEXT("TurnL180"),
                                                      TEXT("TurnR180"),
                                                      TEXT("JumpRise"),
                                                      TEXT("JumpRiseStand"),
                                                      TEXT("Fall"),
                                                      TEXT("Land")};

constexpr int32 GMaxClips = 64;
constexpr int32 GMaxWindows = 8;
constexpr double GTurningClipDeg = 45.0;
constexpr double GOwnAxesCm = 1.0; // Compression moves a joint a hundredth of this

/** What to play instead, tried in turn until something is loaded. Anything not listed falls back to Idle. */
struct FNextBest
{
	EMurimHeroClip Clip;
	EMurimHeroClip Instead;
};

constexpr FNextBest GNextBest[] = {
    {EMurimHeroClip::Idle, EMurimHeroClip::Count},
    {EMurimHeroClip::StairUpSprint, EMurimHeroClip::StairUpJog},
    {EMurimHeroClip::StairUpJog, EMurimHeroClip::StairUpWalk},
    {EMurimHeroClip::StairUpWalk, EMurimHeroClip::Walk},
    {EMurimHeroClip::StairDownSprint, EMurimHeroClip::StairDownJog},
    {EMurimHeroClip::StairDownJog, EMurimHeroClip::StairDownWalk},
    {EMurimHeroClip::StairDownWalk, EMurimHeroClip::Walk},
    {EMurimHeroClip::Sprint, EMurimHeroClip::Jog},
    {EMurimHeroClip::Jog, EMurimHeroClip::Walk},
    {EMurimHeroClip::SprintStopL, EMurimHeroClip::JogStopL},
    {EMurimHeroClip::SprintStopR, EMurimHeroClip::JogStopR},
    {EMurimHeroClip::JumpRiseStand, EMurimHeroClip::JumpRise},
    {EMurimHeroClip::JumpRise, EMurimHeroClip::Fall},
};

EMurimHeroClip NextBest(EMurimHeroClip Clip)
{
	for (const FNextBest& Row : GNextBest)
	{
		if (Row.Clip == Clip)
		{
			return Row.Instead;
		}
	}
	return EMurimHeroClip::Idle;
}

bool ReadBounded(const FJsonObject& Row, const TCHAR* Key, double Min, double Max, double& OutValue)
{
	return Row.TryGetNumberField(Key, OutValue) && FMath::IsFinite(OutValue) && OutValue >= Min && OutValue <= Max;
}

bool ReadWindow(const TSharedPtr<FJsonValue>& Value, FMurimHeroWindow& OutWindow)
{
	const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
	if (!Value.IsValid() || !Value->TryGetArray(Pair) || Pair->Num() != 2 || !(*Pair)[0].IsValid() ||
	    !(*Pair)[1].IsValid() || !(*Pair)[0]->TryGetNumber(OutWindow.Start) || !(*Pair)[1]->TryGetNumber(OutWindow.End))
	{
		return false;
	}
	return FMath::IsFinite(OutWindow.Start) && FMath::IsFinite(OutWindow.End) && OutWindow.Start >= -1.0 &&
	       OutWindow.End > OutWindow.Start && OutWindow.End <= 2.0;
}

bool ReadWindows(const FJsonObject& Row, const TCHAR* Key, TArray<FMurimHeroWindow>& OutWindows)
{
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!Row.TryGetArrayField(Key, Rows) || !Rows || Rows->Num() > GMaxWindows)
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Value : *Rows)
	{
		if (!ReadWindow(Value, OutWindows.AddDefaulted_GetRef()))
		{
			return false;
		}
	}
	return true;
}

/** An asset name goes into a package path, so only plain names pass. */
bool IsPlainName(const FString& Name)
{
	if (Name.IsEmpty() || Name.Len() > 64)
	{
		return false;
	}
	for (const TCHAR Letter : Name)
	{
		if (!FChar::IsAlnum(Letter) && Letter != TEXT('_'))
		{
			return false;
		}
	}
	return true;
}

bool ReadFact(const FJsonObject& Row, FMurimHeroClipFact& OutFact)
{
	return Row.TryGetStringField(TEXT("asset"), OutFact.Asset) && IsPlainName(OutFact.Asset) &&
	       Row.TryGetBoolField(TEXT("loop"), OutFact.bLoop) &&
	       ReadBounded(Row, TEXT("durationSec"), 0.05, 30.0, OutFact.DurationSec) &&
	       ReadBounded(Row, TEXT("speedCmPerSec"), 0.0, 1000.0, OutFact.SpeedCmPerSec) &&
	       ReadBounded(Row, TEXT("strideCm"), 0.0, 1000.0, OutFact.StrideCm) &&
	       ReadWindows(Row, TEXT("left"), OutFact.Planted[0]) && ReadWindows(Row, TEXT("right"), OutFact.Planted[1]);
}

/**
 * The furthest a joint lies from where the mesh has it, seen from its parent. A clip turns joints and never stretches
 * them, so this is nothing. An import that gives the clip other joint axes keeps every joint in its place in the world
 * and still tears each limb, and only this shows it. The hips are free to move, so they are left out.
 */
double WorstAxesCm(const FMurimHeroRig& Rig, const TArray<FTransform>& Local, int32& OutBone)
{
	double Worst = 0.0;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const double Off = Rig.UnderPelvis[Bone] && Bone != Rig.Pelvis
		                       ? FVector::Dist(Local[Bone].GetLocation(), Rig.RefLocal[Bone].GetLocation())
		                       : 0.0;
		if (Off > Worst)
		{
			Worst = Off;
			OutBone = Bone;
		}
	}
	return Worst;
}

/** The one stretch a loop's foot is down. A foot held across the seam is listed as two windows, joined again here. */
FMurimHeroWindow LoopWindow(const TArray<FMurimHeroWindow>& Listed, int32 Side)
{
	constexpr double Seam = 0.005;
	if (Listed.IsEmpty())
	{
		const double Start = Side == 0 ? 0.0 : 0.5;
		return FMurimHeroWindow{Start, Start + 0.35};
	}
	const FMurimHeroWindow& First = Listed[0];
	const FMurimHeroWindow& Last = Listed.Last();
	if (Listed.Num() > 1 && First.Start < Seam && Last.End > 1.0 - Seam)
	{
		return FMurimHeroWindow{Last.Start, 1.0 + First.End};
	}
	return First;
}
} // namespace

const TCHAR* FMurimHeroClipSet::NameOf(EMurimHeroClip Clip)
{
	return Clip == EMurimHeroClip::Count ? TEXT("None") : GClipNames[static_cast<int32>(Clip)];
}

EMurimHeroClip FMurimHeroClipSet::FromName(const FString& Name)
{
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		if (Name == GClipNames[Index])
		{
			return static_cast<EMurimHeroClip>(Index);
		}
	}
	return EMurimHeroClip::Count;
}

EMurimHeroClip FMurimHeroClipSet::Resolve(EMurimHeroClip Clip) const
{
	while (Clip != EMurimHeroClip::Count && !Has(Clip))
	{
		Clip = NextBest(Clip);
	}
	return Clip;
}

bool FMurimHeroClipSet::ReadRow(const TSharedPtr<FJsonValue>& Value, FString& OutReason)
{
	const TSharedPtr<FJsonObject>* Row = nullptr;
	FString Name;
	if (!Value.IsValid() || !Value->TryGetObject(Row) || !(*Row)->TryGetStringField(TEXT("name"), Name))
	{
		OutReason = TEXT("a clip has no name");
		return false;
	}
	const EMurimHeroClip Clip = FromName(Name);
	if (Clip == EMurimHeroClip::Count)
	{
		return true; // A clip for a later version
	}
	FMurimHeroClipFact Fact;
	if (!ReadFact(**Row, Fact))
	{
		OutReason = FString::Printf(TEXT("clip %s has a missing or out of range value"), NameOf(Clip));
		return false;
	}
	Fact.bListed = true;
	Facts[static_cast<int32>(Clip)] = MoveTemp(Fact);
	return true;
}

void FMurimHeroClipSet::ClearFacts()
{
	for (FMurimHeroClipFact& Fact : Facts)
	{
		Fact = FMurimHeroClipFact{};
	}
}

bool FMurimHeroClipSet::LoadFacts(const FString& OverrideFullPath)
{
	const FString Path = OverrideFullPath.IsEmpty()
	                         ? UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::HeroAnimation)
	                         : OverrideFullPath;
	ClearFacts();
	TSharedPtr<FJsonObject> Root;
	FString Reason;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	double Schema = 0.0;
	bool bOk = UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, MurimDataFiles::HeroAnimation, Root, Reason);
	if (bOk && (!Root->TryGetNumberField(TEXT("schemaVersion"), Schema) || Schema != 1.0 ||
	            !Root->TryGetArrayField(TEXT("clips"), Rows) || !Rows || Rows->Num() > GMaxClips))
	{
		bOk = false;
		Reason = TEXT("schemaVersion 1 and a bounded clips list are required");
	}
	for (int32 Index = 0; bOk && Index < Rows->Num(); ++Index)
	{
		bOk = ReadRow((*Rows)[Index], Reason);
	}
	if (!bOk)
	{
		ClearFacts();
		UE_LOG(LogMurimGame, Warning, TEXT("Hero clips are unavailable (%s). The hero keeps her reference pose."),
		       *Reason);
	}
	return bOk;
}

FMurimHeroPrint FMurimHeroClipFeet::PrintAt(int32 Side, double Time01) const
{
	const TArray<FMurimHeroPrint>& Row = Prints[Side];
	if (Row.Num() < 2)
	{
		return FMurimHeroPrint{};
	}
	const double At = FMath::Clamp(Time01, 0.0, 1.0) * (Row.Num() - 1);
	const int32 Low = FMath::Min(FMath::FloorToInt32(At), Row.Num() - 2);
	const double Alpha = At - Low;
	const FMurimHeroPrint& A = Row[Low];
	const FMurimHeroPrint& B = Row[Low + 1];
	FMurimHeroPrint Out;
	Out.BallCm = FMath::Lerp(A.BallCm, B.BallCm, Alpha);
	Out.YawDeg = A.YawDeg + FRotator::NormalizeAxis(B.YawDeg - A.YawDeg) * Alpha;
	Out.PitchDeg = FMath::Lerp(A.PitchDeg, B.PitchDeg, Alpha);
	Out.RollDeg = A.RollDeg + FRotator::NormalizeAxis(B.RollDeg - A.RollDeg) * Alpha;
	return Out;
}

double FMurimHeroClipFeet::TurnAt(double Time01) const
{
	if (TurnDeg.Num() < 2)
	{
		return 0.0;
	}
	const double At = FMath::Clamp(Time01, 0.0, 1.0) * (TurnDeg.Num() - 1);
	const int32 Low = FMath::Min(FMath::FloorToInt32(At), TurnDeg.Num() - 2);
	return FMath::Lerp(TurnDeg[Low], TurnDeg[Low + 1], At - Low);
}

void FMurimHeroClipSet::Measure(const FMurimHeroRig& Rig, FSampler Sampler)
{
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		Feet[Index] = FMurimHeroClipFeet{};
		Refusals[Index].Reset();
		if (bLoaded[Index] && Rig.IsUsable())
		{
			MeasureClip(Rig, static_cast<EMurimHeroClip>(Index), Sampler);
		}
	}
}

int32 FMurimHeroClipSet::CountInUse() const
{
	int32 Count = 0;
	for (const bool bUsed : bLoaded)
	{
		Count += bUsed ? 1 : 0;
	}
	return Count;
}

void FMurimHeroClipSet::ListUnused(TArray<FString>& OutLines) const
{
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		if (!bLoaded[Index])
		{
			const TCHAR* Name = NameOf(static_cast<EMurimHeroClip>(Index));
			OutLines.Add(Refusals[Index].IsEmpty()
			                 ? FString::Printf(TEXT("%s is missing"), Name)
			                 : FString::Printf(TEXT("%s was refused: it %s"), Name, *Refusals[Index]));
		}
	}
}

void FMurimHeroClipSet::Refuse(EMurimHeroClip Clip, const FString& Reason)
{
	const int32 Index = static_cast<int32>(Clip);
	Feet[Index] = FMurimHeroClipFeet{};
	bLoaded[Index] = false;
	Refusals[Index] = Reason;
	UE_LOG(LogMurimGame, Warning, TEXT("Hero clip %s %s. It is not used."), NameOf(Clip), *Reason);
}

void FMurimHeroClipSet::MeasureClip(const FMurimHeroRig& Rig, EMurimHeroClip Clip, FSampler Sampler)
{
	FMurimHeroClipFeet& Out = Feet[static_cast<int32>(Clip)];
	Out.TurnDeg.Reserve(FMurimHeroClipFeet::Samples);
	Out.Prints[0].Reserve(FMurimHeroClipFeet::Samples);
	Out.Prints[1].Reserve(FMurimHeroClipFeet::Samples);
	TArray<FTransform> Local = Rig.RefLocal;
	TArray<FTransform> Component;
	double LastTurn = 0.0;
	double FirstTurn = 0.0;
	for (int32 Sample = 0; Sample < FMurimHeroClipFeet::Samples; ++Sample)
	{
		Sampler(Clip, static_cast<double>(Sample) / (FMurimHeroClipFeet::Samples - 1), Local);
		int32 Torn = 0;
		if (const double Off = Sample == 0 ? WorstAxesCm(Rig, Local, Torn) : 0.0; Off > GOwnAxesCm)
		{
			Refuse(Clip, FString::Printf(TEXT("has other joint axes than the mesh, %s is %.1f cm out"),
			                             *Rig.Names[Torn].ToString(), Off));
			return;
		}
		Rig.ToComponent(Local, Component);
		const FVector Across = Component[Rig.Legs[1].Thigh].GetLocation() - Component[Rig.Legs[0].Thigh].GetLocation();
		const double Turn = MurimHeroMath::YawOf(FVector(Across.Y, -Across.X, 0.0)) - Rig.ForwardYawDeg;
		LastTurn += FRotator::NormalizeAxis(Turn - LastTurn);
		FirstTurn = Sample == 0 ? LastTurn : FirstTurn;
		Out.TurnDeg.Add(LastTurn);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Out.Prints[Side].Add(Rig.Legs[Side].PrintOf(Component[Rig.Legs[Side].Foot], FVector::UpVector));
		}
	}
	if (FMath::Abs(FirstTurn) > GTurningClipDeg)
	{
		// Imported turned on its root. It would run sideways with every foot perfectly planted.
		Refuse(Clip, FString::Printf(TEXT("begins facing %.0f degrees away from the mesh"), FirstTurn));
		return;
	}
	if (FMath::Abs(Out.TurnDeg.Last() - Out.TurnDeg[0]) < GTurningClipDeg)
	{
		Out.TurnDeg.Reset();
	}
	for (int32 Sample = 0; Sample < FMurimHeroClipFeet::Samples; ++Sample)
	{
		const double Back = -Rig.ForwardYawDeg - (Out.TurnDeg.IsEmpty() ? 0.0 : Out.TurnDeg[Sample]);
		for (TArray<FMurimHeroPrint>& Row : Out.Prints)
		{
			Row[Sample].BallCm = MurimHeroMath::YawQuat(Back).RotateVector(Row[Sample].BallCm);
			Row[Sample].YawDeg = FRotator::NormalizeAxis(Row[Sample].YawDeg + Back);
		}
	}
	Out.bMeasured = true;
	if (Fact(Clip).bLoop && Fact(Clip).StrideCm > 1.0)
	{
		MeasureStep(Clip, 0);
		MeasureStep(Clip, 1);
	}
}

void FMurimHeroClipSet::MeasureStep(EMurimHeroClip Clip, int32 Side)
{
	const FMurimHeroClipFact& Row = Fact(Clip);
	FMurimHeroClipFeet& Out = Feet[static_cast<int32>(Clip)];
	FMurimHeroStep& Step = Out.Steps[Side];
	const FMurimHeroWindow Window = LoopWindow(Row.Planted[Side], Side);
	const double Length = FMath::Clamp(Window.End - Window.Start, 0.05, 0.9);
	Step.Strike = FMath::Frac(Window.Start);
	Step.Lift = Step.Strike + Length;
	const auto At = [&Out, Side](double Phase) { return Out.PrintAt(Side, FMath::Frac(Phase)); };

	// While it is planted the foot runs back under the body, so the middle of the window tells the ground speed.
	const FVector Early = At(Step.Strike + Length * 0.2).BallCm;
	const FVector Late = At(Step.Strike + Length * 0.8).BallCm;
	const FVector Drive = (Early - Late) / (Length * 0.6);
	Step.TravelCm = Drive.X > Row.StrideCm * 0.5 ? Drive.X : Row.StrideCm;
	Step.StrikeCm = Early + FVector(Step.TravelCm, 0.0, Drive.Z) * (Length * 0.2);
	Step.StrikeYawDeg = At(Step.Strike + Length * 0.3).YawDeg;

	const auto Ground = [&](double Phase)
	{ return At(Phase).BallCm + FVector(Step.TravelCm, 0.0, Drive.Z) * (Phase - Step.Lift); };
	const FVector From = Ground(Step.Lift);
	const FVector To = Ground(Step.Strike + 1.0);
	// At lift-off the sole already hangs from rolled-up toes. That height goes early in the swing, not all along it.
	const double RollCm = FMath::Max(0.0, From.Z - Ground(Step.Strike + Length * 0.2).Z);
	double Reached = 0.0;
	for (int32 Point = 0; Point < FMurimHeroStep::Points; ++Point)
	{
		const double Alpha = static_cast<double>(Point) / (FMurimHeroStep::Points - 1);
		const FVector Here = Ground(FMath::Lerp(Step.Lift, Step.Strike + 1.0, Alpha));
		const double Share = To.X - From.X > 5.0 ? (Here.X - From.X) / (To.X - From.X) : MurimHeroMath::Ease(Alpha);
		Reached = FMath::Clamp(FMath::Max(Reached, Share), 0.0, 1.0);
		Step.Reach[Point] = Point == FMurimHeroStep::Points - 1 ? 1.0 : Reached;
		const double Base =
		    FMath::Lerp(From.Z - RollCm, To.Z, Share) + RollCm * (1.0 - MurimHeroMath::Ease(Alpha * 5.0));
		Step.ArcCm[Point] = FMath::Max(0.0, Here.Z - Base);
	}
	Step.ArcCm[0] = 0.0;
	Step.ArcCm[FMurimHeroStep::Points - 1] = 0.0;
}
