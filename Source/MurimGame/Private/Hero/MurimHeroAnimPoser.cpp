#include "Hero/MurimHeroAnimPoser.h"

namespace
{
constexpr double GMaxCarrySpeed = 16.0; // Radians a second an old pose may pass on
// The legs must answer at once. Arms and neck are still swinging and would stop dead with them. An arm that is most of
// a swing away takes longer still, so her hands settle a beat after her weight.
constexpr double GUpperCarryHalfLifeSec = 0.07;
constexpr double GUpperHalfLifePerRad = 0.035;
constexpr double GMaxPelvisDropCm = 26.0;
constexpr double GLevelPelvisDropCm = 11.0;
constexpr double GMaxPelvisRiseCm = 14.0;
constexpr double GFreeShiftCm = 2.0; // Standing, the hips may be this far from over the feet
constexpr double GFullShiftCm = 5.0; // From here they go all the way
constexpr double GMostShiftCm = 16.0;
constexpr double GShiftHalfLifeSec = 0.08;
constexpr double GHeelDegPerSec = 900.0;
constexpr double GComesBackDegPerSec = 1200.0;
constexpr double GHalfLifePerRad = 0.030; // A pose far from the new one takes longer to leave, so no joint is flung
constexpr double GHangingToeCm = 9.5;     // From the ball joint to the outside of the sandal as it turns over
constexpr double GHangsCmPerSec = 280.0;  // Rising for it at once would jerk the knee
constexpr double GAnkleUnderHipCm = 16.0;
constexpr double GSandalCmPerSec = 140.0; // Aside for the other sandal. At once it jolts the leg, slower the shoes cross
constexpr double GMostToeBendDeg = 62.0;
constexpr double GToesBackDegPerSec = 800.0; // Off the ground they straighten out in a tenth of a second
constexpr double GToesDegPerSec2 = 40000.0;
constexpr double GToesFeelGroundCm = 2.0;
constexpr double GPastVerticalDeg = 15.0;
constexpr double GFlatEnoughDeg = -15.0;
constexpr double GHeelOverStepSec = 0.08;
constexpr double GStepBelowCm = 8.0;         // Half a riser, before the body itself has reached the stair
constexpr double GFinishReachingSec = 0.025; // Give the landing its last fraction of a step
constexpr double GWalkExtendDegPerSec = 720.0;
constexpr double GJogExtendDegPerSec = 1200.0;
constexpr double GSprintExtendDegPerSec = 1800.0;
constexpr double GInAirFromCm = 3.0; // So much higher the clip has the foot than it is
constexpr double GInAirCm = 8.0;
constexpr double GFlatAheadSec = 0.07;
constexpr double GFlatDegPerSec = 700.0;
constexpr double GNearerCm = 1.5;         // It may move so far on the ground, half of what counts as a slide
constexpr double GKneeRadPerSec2 = 900.0; // Faster than any clip of hers takes a straightening knee back
constexpr double GStretchedClearCm = 2.6;
constexpr double GHeelStepCm = 2.5; // Ground this far over the plane the foot lands on is a step, not paving
constexpr double GFallFadePerSec = 7.0;
constexpr double GSoftenPerSec = 9.0;
constexpr double GPelvisAheadSec = 0.12;
constexpr double GLandAheadSec = 0.04;
constexpr double GHeelAheadSec = 0.05;
constexpr double GPushOffPitchDeg = -52.0; // The heel on the last frame of a long stride
constexpr double GMostAheadDropCm = 14.0;
constexpr double GSoonHalfLifeSec = 0.06;
constexpr double GGoesDownCm = 1.0;     // Under the lowest of their own way they may go this far down for a foot
constexpr double GWalkLeadsMore = 0.5;  // Than the model's lead, which is made for a run
constexpr double GRunLeadsMore = 0.0;   // Running she comes round almost in one piece
constexpr double GLooksAhead = 0.25;    // Of the lead, by the head alone
constexpr double GRunLooksAhead = 0.15; // Running, the model's lead is large already
constexpr double GWalkChestHalfLifeSec = 0.03;
constexpr double GRunChestHalfLifeSec = 0.027;
constexpr double GEyesHalfLifeSec = 0.02;
// The higher, the later a chest or a head slows down on its way to where she will go.
constexpr double GWalkArrivesAt = 3.0;
constexpr double GRunArrivesAt = 2.0;
constexpr double GNewWishHalfLifeSec = 0.11; // To look from where the last turn led to where the next one leads
constexpr double GLevelHalfLifeSec = 0.05;   // A wall can take her speed in one frame. Her head may not nod with it
// The outside elbow balances the turn.
// The inside one is hardly tucked, because the armlet needs its room on whichever side she turns to.
constexpr double GOpensPerDeg = 2.2;
constexpr double GFullFoldCos = 0.71; // Apply the full bend below 45 degrees, none near the front of the swing (75).
constexpr double GNoFoldCos = 0.26;
constexpr double GWallTakesArmDeg = 5.0;
constexpr double GWallTakesFoldDeg = 22.0; // Let the forearm unwind more gradually than the shoulder opens.
constexpr double GForearmDelaySec = 0.012;
constexpr double GMostForearmLagDeg = 3.0;
constexpr double GMostPalmLagDeg = 6.0;
constexpr double GPalmHalfLifeSec = 0.014;
constexpr double GBackArcDeg = 4.0; // About two more centimetres between the rear elbow and her ribs
constexpr double GArmBlendSec = 0.10;
constexpr double GTucksPerDeg = 0.12;
constexpr double GMostTuckDeg = 1.0;
constexpr double GDrivesPerDeg = 1.35; // The authored run already takes the elbow well behind her.
constexpr double GAllBehindDeg = 35.0; // An upper arm this far back takes the whole of it, one under her nothing
constexpr double GMostLagCm = 14.0;
constexpr double GJogFootTurnDeg = 30.0; // A foot that still points along the approach
constexpr double GJogLagCm = 12.0;       // Over the foot still pushing off on the outside of the turn
constexpr double GJogLagAheadSec = 0.03; // Begun before the leg is at its full length, or the hips would jump back
constexpr double GLagHalfLifeSec = 0.012;
constexpr double GLagEasesSec = 0.016;
constexpr double GJogReturnSec = 0.03; // Centre the hips again before the other foot comes down
constexpr double GShortByCm = 0.3;
constexpr double GBodyCmPerSec2 = 5000.0; // Every start, stop and turn of the movement model is gentler than this
constexpr double GBodyUpCmPerSec2 = 2500.0;
constexpr double GBehindHalfLifeSec = 0.035;
constexpr double GMostBehindCm = 7.0;
constexpr double GHeelBackDegPerSec = 250.0;
constexpr double GHeelDegPerSec2 = 45000.0;
constexpr double GFreeHeelDegPerSec2 = 20000.0; // Of a foot in the air, which has the time
constexpr double GWalksCmPerSec = 220.0;
constexpr double GReadySec = 0.08;
constexpr double GReadyKneeRad = 0.38; // 22 degrees
constexpr double GReadyRoomCm = 1.0;
constexpr double GRecoveryBlendSec = 0.075;
constexpr double GRecoveryExitSec = 0.32;   // Keep the first step out of a pivot from reaching back again
constexpr double GClearForRecoveryCm = 7.0; // By then the toes are clear even with the heel high
constexpr double GStartFolding = 0.46;      // The ankle trails the hip by this fraction of the leg
constexpr double GMostBehindHip = 0.60;     // Just over 45 cm on her rig
constexpr double GWalksOverCm = 3.0;       // The same at a walk, whose legs are straighter
constexpr double GOnePlaneCm = 1.5;        // Feet this far off one plane stand on paving, twice as far on two levels
constexpr double GLeastSlopeTilt = 0.0002; // One degree
constexpr double GSlopeTilt = 0.0024;      // Four degrees
constexpr double GLevelTilt = 0.0387;      // 16 degrees, as what is missing of an upright normal
constexpr double GFaceAheadCm = 12.0;      // Of the head joint
constexpr double GKneeAheadCm = 6.6;
constexpr double GFingerAheadCm = 2.0;
constexpr double GPassingReach = 0.22; // Of the leg, between the hips and an ankle in the air

bool Jogs(const FMurimHeroPoseInput& Input)
{
	return Input.Score.SampleCount > 0 && Input.Score.Samples[0].Clip == EMurimHeroClip::Jog;
}

/** The torso leads into a corner. The outside foot can still point down the old path as she comes out. */
bool JoggingTurn(const FMurimHeroPoseInput& Input)
{
	if (!Jogs(Input) || Input.Score.bOnTreads)
	{
		return false;
	}
	for (const FMurimHeroFootGoal& Foot : Input.Goals)
	{
		if (Foot.bPlanted &&
		    FMath::Abs(FRotator::NormalizeAxis(Foot.Print.YawDeg - Input.FacingYawDeg)) > GJogFootTurnDeg)
		{
			return true;
		}
	}
	return FMath::Abs(Input.TorsoLeadDeg) > 1.0;
}

FVector TurnBetween(const FQuat& From, const FQuat& To)
{
	FQuat Delta = To * From.Inverse();
	Delta.EnforceShortestArcWith(FQuat::Identity);
	return Delta.ToRotationVector();
}

bool Finite(const FTransform& Transform)
{
	return !Transform.ContainsNaN();
}

/** In a sprint both legs carry the hips through flight. As she brakes, only a foot already down can pull on them. */
bool CarriesThroughFlight(const FMurimHeroScore& Score)
{
	const EMurimHeroClip Clip = Score.SampleCount > 0 ? Score.Samples[0].Clip : EMurimHeroClip::Count;
	return Score.bSprints && Clip != EMurimHeroClip::SprintStopL && Clip != EMurimHeroClip::SprintStopR;
}

void TurnBone(FTransform& InOutBone, const FQuat& Turn)
{
	InOutBone.SetRotation((Turn * InOutBone.GetRotation()).GetNormalized());
}

/** How much of the mix belongs to a clip that joins the ones before it. */
struct FMixShare
{
	float Legs = 0.0f;
	float Upper = 0.0f; // Of the spine and all it carries
	bool bArms = true;
};

void BlendIn(const FMurimHeroRig& Rig, const TArray<FTransform>& Clip, const FMixShare& Share, TArray<FTransform>& Out)
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		if (Share.bArms || !Rig.InArms[Bone])
		{
			Out[Bone].BlendWith(Clip[Bone], Rig.OverHips[Bone] ? Share.Upper : Share.Legs);
		}
	}
}

void EaseFall(const FMurimHeroPoseInput& Input, double& InOutLife, double& InOutSec)
{
	const double Most = Input.Dt * GFallFadePerSec;
	InOutLife = Input.bSnap ? Input.Score.FallLife : InOutLife;
	InOutLife += FMath::Clamp(Input.Score.FallLife - InOutLife, -Most, Most);
	InOutSec = Input.Score.FallLife > 0.0 ? Input.Score.FallSec : InOutSec + Input.Dt;
}

/** What one bone of her trunk hands on to the next as the pose goes up from the hips. */
struct FTrunkTurn
{
	FQuat HipsLean = FQuat::Identity;
	FQuat HipsAsInClip = FQuat::Identity;
	FQuat Below = FQuat::Identity; // The lean of the bone under this one
	double LeadStepDeg = 0.0;      // Each bone's part of the lead
	int32 Next = 0;                // Of the bones that share the lead
	bool bLeans = false;
};

/** Hips and thighs of a trunk that leans. False for any other bone. */
bool LeanHips(const FMurimHeroRig& Rig, int32 Bone, const FQuat& LocalTurn, FTrunkTurn& Trunk, FTransform& InOutBone)
{
	if (!Trunk.bLeans)
	{
		return false;
	}
	if (Bone == Rig.Pelvis)
	{
		Trunk.HipsAsInClip = InOutBone.GetRotation();
		Trunk.Below = Trunk.HipsLean;
		TurnBone(InOutBone, Trunk.Below);
		return true;
	}
	if (Bone == Rig.Legs[0].Thigh || Bone == Rig.Legs[1].Thigh)
	{
		// The leg moves with its hip joint and stays as upright as in the clip. The foot belongs to the ground.
		InOutBone.SetRotation((Trunk.HipsAsInClip * LocalTurn).GetNormalized());
		return true;
	}
	return false;
}

/** Spine and neck, which share the lead and the lean. False for any other bone and when there is nothing to share. */
bool TurnSpine(const FMurimHeroRig& Rig, int32 Bone, TFunctionRef<FQuat(double)> LeanBy, FTrunkTurn& Trunk,
               FTransform& InOutBone)
{
	if (Trunk.Next >= Rig.Lead.Num() || Bone != Rig.Lead[Trunk.Next])
	{
		return false;
	}
	const int32 Link = Trunk.Next++;
	if (Trunk.LeadStepDeg == 0.0 && !Trunk.bLeans)
	{
		return false;
	}
	const FQuat Here = Trunk.bLeans ? LeanBy(Rig.LeadLeanShare[Link]) : FQuat::Identity;
	TurnBone(InOutBone, Here * MurimHeroMath::YawQuat(Trunk.LeadStepDeg) * Trunk.Below.Inverse());
	Trunk.Below = Here;
	return true;
}

/** The side whose upper arm this bone is, on a rig whose chest is known. */
int32 UpperArmSide(const FMurimHeroRig& Rig, int32 Bone)
{
	if (Rig.Chest == INDEX_NONE)
	{
		return INDEX_NONE;
	}
	return Bone == Rig.UpperArms[0] ? 0 : Bone == Rig.UpperArms[1] ? 1 : INDEX_NONE;
}

/** Where a foot should stand, in component space: from its place in the clip to its goal, as far as that holds it. */
FMurimHeroPrint WantedPrint(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& InClip,
                            double& InOutFlatDeg)
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const double ComponentYaw = MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	FMurimHeroPrint Print = InClip;
	const double ClipZ = Print.BallCm.Z;
	FVector Ball = Input.ComponentToWorld.InverseTransformPosition(Goal.Print.BallCm);
	Ball += Input.ComponentToWorld.InverseTransformVectorNoScale(Goal.RollCm);
	Ball.Z += Goal.LiftCm;
	// StepAir lets a planted foot rise before it follows the body, so the clip's sideways pull starts late as well.
	const bool bPushingOff = Input.Score.Feet[Side].bAir && Goal.PushesOff();
	// Both end gently, or the leg would swing on with a jerk as the clip gets all of it.
	const double Held = Input.Score.Feet[Side].bAir ? MurimHeroMath::Ease(Goal.Hold) : Goal.Hold;
	const double Grip = bPushingOff ? 1.0 - FMath::Square(MurimHeroMath::Ease(1.0 - Goal.Hold)) : Held;
	const double Height = FMath::Lerp(Print.BallCm.Z, Ball.Z, Held);
	Print.BallCm = FMath::Lerp(Print.BallCm, Ball, Grip);
	Print.BallCm.Z = Height;
	Print.BallCm += Input.ComponentToWorld.InverseTransformVectorNoScale(Goal.HeldBackCm); // In the air as well
	const double Yaw = Goal.Print.YawDeg - ComponentYaw;
	Print.YawDeg += FRotator::NormalizeAxis(Yaw - Print.YawDeg) * Grip;
	// The heel of a foot in the air is no guide to how it stands.
	const bool bStands = Goal.bPlanted || (Goal.LandSec >= 0.0 && Goal.LandSec < GFlatAheadSec);
	const double InAir = MurimHeroMath::Ease((ClipZ - Goal.LiftCm - GInAirFromCm) / (GInAirCm - GInAirFromCm));
	const double Flat = bStands && !Input.Score.bOnTreads ? -Print.PitchDeg * InAir * Goal.Hold : 0.0;
	const double MostFlat = GFlatDegPerSec * Input.Dt;
	InOutFlatDeg = Input.bSnap ? Flat : FMath::Clamp(Flat, InOutFlatDeg - MostFlat, InOutFlatDeg + MostFlat);
	Print.PitchDeg += InOutFlatDeg + Goal.TipDeg * Goal.Hold;
	if (Goal.bPlanted)
	{
		Print.RollDeg *= 0.25;
	}
	return Print;
}

/** A shallow joint between planks can be too small to count as a stair but still catch the heel. */
double ClearSeamDeg(const FMurimHeroPoseInput& Input, const FMurimHeroFootGoal& Goal, double Pitch)
{
	const bool bArrives = Goal.LandSec >= 0.0 && Goal.LandSec < GFlatAheadSec;
	if ((!bArrives && !Goal.bPlanted) || Goal.bAtRim || Input.Score.bOnTreads || Goal.Hold < 1.0 ||
	    Goal.UnderHeelCm == FMurimHeroFootGoal::NoGround || Goal.Normal.Z < 0.999)
	{
		return Pitch;
	}
	const FVector Along = MurimHeroMath::YawQuat(Goal.Print.YawDeg).GetForwardVector();
	const double Slope = FVector::DotProduct(Along, Goal.Normal) / Goal.Normal.Z;
	const double Rise = Goal.UnderHeelCm - Goal.Print.BallCm.Z - FMurimHeroRig::HeelToBallCm * Slope;
	if (Rise <= 0.5 || Rise > GHeelStepCm)
	{
		return Pitch;
	}
	const double Down = MurimHeroMath::Ease((GFlatAheadSec - Goal.LandSec) / GFlatAheadSec);
	return FMath::Min(Pitch, -Down * FMath::RadiansToDegrees(FMath::Asin(Rise / FMurimHeroRig::HeelToBallCm)));
}

/** The swing may ask for more fold than a knee has, or to pass over the hip on a steep climb. Pass so much lower. */
double FoldUnderHipCm(const FMurimHeroLeg& Leg, const FVector& Hip, const FVector& Ankle)
{
	const double Least = FMurimHeroLegSolve::MinReachCm(Leg);
	const double Under = FMath::Sqrt(FMath::Max(0.0, Least * Least - FVector::DistSquared2D(Hip, Ankle)));
	return FMath::Max(0.0, Ankle.Z - (Hip.Z - FMath::Max(Under, GAnkleUnderHipCm)));
}

/** With the toes pointing down, the outside of the sandal extends past the flat sole probe. */
void ClearHangingToes(const FMurimHeroPoseInput& Input, const FMurimHeroFootGoal& Goal, double& InOutHangCm,
                      FMurimHeroPrint& InOutPrint)
{
	const bool bHangs =
	    InOutPrint.PitchDeg < -60.0 && Goal.UnderToesCm > FMurimHeroFootGoal::NoGround && Goal.Hold >= 1.0;
	const double Needs = bHangs ? GHangingToeCm * MurimHeroMath::Ease((-InOutPrint.PitchDeg - 60.0) / 32.0) : 0.0;
	InOutHangCm = Input.bSnap ? Needs : FMath::Min(Needs, InOutHangCm + GHangsCmPerSec * Input.Dt);
	if (bHangs)
	{
		const double Ground = Goal.UnderToesCm - Input.ComponentToWorld.GetLocation().Z;
		InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, Ground + InOutHangCm);
	}
}

/**
 * Over the ground it is above now. On the way down that is still the upper step, not the one it is aimed at.
 * On the way up the lifted foot can run out of room under the hip. Without a tread below the toes,
 * lower the assumed ground by the same amount so the toes stay in their swing.
 */
double GroundUnderToesCm(const FMurimHeroPoseInput& Input, const FMurimHeroFootGoal& Goal, double WantedCm,
                         double FoldCm)
{
	const double BodyZ = Input.ComponentToWorld.GetLocation().Z;
	const bool bClimbing = Input.Score.bOnTreads && Goal.LandSec >= 0.0 && Goal.LandCm.Z > BodyZ + GHeelStepCm;
	const double LowerCm = bClimbing && Goal.UnderToesCm == FMurimHeroFootGoal::NoGround ? FoldCm : 0.0;
	return FMath::Max(WantedCm - Goal.LiftCm - LowerCm, Goal.UnderToesCm - BodyZ);
}

bool CanPass(const FMurimHeroPoseInput& Input, int32 Side)
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	return !Goal.bPlanted && !Input.Score.Feet[Side].bAir;
}

// The heel rocks around the ball on release. The toe of a high free foot can meet the other ankle
// while the two soles are still clear of each other.
struct FSandal
{
	FVector Heel, Toe, Ankle;

	FSandal(const FMurimHeroLeg& Leg, FMurimHeroPrint Print, const FVector& Normal, double HeelDeg)
	{
		Print.PitchDeg += HeelDeg;
		const FTransform Foot = Leg.FootOf(Print, Normal);
		const FQuat Along = Foot.GetRotation() * Leg.FlatFromFoot.Inverse();
		const FVector Centre = Foot.GetLocation() + Along.GetUpVector() * (Leg.BallFromAnkle.Z + 3.5);
		Heel = Centre - Along.GetForwardVector() * 1.5;
		Toe = Centre + Along.GetForwardVector() * (Leg.BallFromAnkle.X + 2.5);
		Ankle = Foot.GetLocation() + FVector::UpVector * 4.0;
	}

	// The higher sandal passes both the sole and the ankle below it.
	FVector GapTo(const FSandal& Other) const
	{
		FVector A, B;
		FMath::SegmentDistToSegmentSafe(Heel, Toe, Other.Heel, Other.Toe, A, B);
		const FVector Gap = B - A;
		FMath::SegmentDistToSegmentSafe(Heel, Toe, Other.Heel, Other.Ankle, A, B);
		// With the soles already passing, a heel on the far side must not reverse the step.
		const FVector ToAnkle = B - A;
		return ToAnkle.SizeSquared() < Gap.SizeSquared() && FVector::DotProduct(ToAnkle.GetSafeNormal2D(), Gap) > 0.0
		           ? ToAnkle
		           : Gap;
	}

	// At the edge of the clear footprint, take only the part of a step that fits.
	FVector WithinBody(FVector By, bool bShared, double LiftCm) const
	{
		constexpr double InsideCm = 31.0; // Inside the capsule, including a 3 cm margin.
		if (!bShared)
		{
			for (const FVector& End : {Toe, Heel})
			{
				if (End.Size2D() <= InsideCm)
				{
					By = (End + By).GetClampedToMaxSize2D(InsideCm) - End;
				}
			}
		}
		if (FMath::Max((Toe + By).Size2D(), (Heel + By).Size2D()) <= InsideCm + UE_KINDA_SMALL_NUMBER)
		{
			return By;
		}
		return bShared ? FVector::ZeroVector : FVector::UpVector * (By.Size2D() * MurimHeroMath::Ease(LiftCm / 5.0));
	}
};

/** Horizontal step for the right foot, reversed for the left. A loaded ankle needs a little more space. */
FVector SandalStep(const FMurimHeroPoseInput& Input, const FSandal (&Shoes)[2], bool bShared)
{
	const bool bLeftOver = bShared ? Input.Goals[0].LiftCm > Input.Goals[1].LiftCm : CanPass(Input, 0);
	const FVector Gap = bLeftOver ? Shoes[0].GapTo(Shoes[1]) : -Shoes[1].GapTo(Shoes[0]);
	const double Width = bShared ? 10.5 : 11.0;
	if (Gap.SizeSquared() >= FMath::Square(Width))
	{
		return FVector::ZeroVector;
	}
	const double Across = FMath::Sqrt(FMath::Square(Width) - Gap.Z * Gap.Z);
	const double Shift = bShared ? (Width - Gap.Size()) * 0.5 : Across - Gap.Size2D();
	return Gap.GetSafeNormal2D() * FMath::Min(6.0, Shift);
}

// Taking up the whole clearance in one frame can fold a straight knee abruptly on release.
// When both feet can move, ease in each one's share as its knee bends.
double FreeKnee(const FMurimHeroLeg& Leg, double ReachSq)
{
	const double Straight = FMath::Square(FMurimHeroLegSolve::StraightCm(Leg));
	const double Soft = FMath::Square(FMurimHeroLegSolve::SoftReachCm(Leg));
	return MurimHeroMath::Ease((Straight - ReachSq) / (Straight - Soft));
}

double PassingWidthCm(const FMurimHeroPoseInput& Input)
{
	const bool bTurning = Input.Score.bTurnsOnBall ||
	                      ((Input.Score.bStarts || Input.Score.bPaces) && !Input.Score.bWalks && Input.Score.bTurning);
	// A wall can stop the stride with the old support still across the new
	// line. Carry the free foot around it until it can set down at rest.
	const bool bStopping = Input.BrakeLeftSec > 0.0 || Input.Score.bStanding || Input.Score.bComesToRest;
	return bTurning ? 12.0 : bStopping ? 8.0 : 0.0;
}

/** How the free leg gets past the one that carries her. */
struct FSwingPass
{
	FVector Right = FVector::ZeroVector; // Of the way she faces, in component space
	double Shuffling = 0.0;              // One at rest, zero from a slow walk on
	double Transfer = 0.0;               // How far her weight is still going over to the new line of travel
	double Low = 0.0;                    // How far the foot passes at the bottom of its arc
	double WidthCm = 0.0;                // Between the ankles
};

/** A planted foot on the other foot's side of the body. */
bool StandsCrossed(const FMurimHeroPoseInput& Input, const FVector& Right, int32 Side)
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector At = Input.ComponentToWorld.InverseTransformPosition(Goal.Print.BallCm);
	return Goal.bPlanted && FVector::DotProduct(At, Right) * (Side ? -1.0 : 1.0) > 3.0;
}

FSwingPass SwingPass(const FMurimHeroPoseInput& Input, double PassCm)
{
	FSwingPass Pass;
	Pass.Right = Input.ComponentToWorld.InverseTransformVectorNoScale(
	    MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector());
	Pass.Shuffling = 1.0 - MurimHeroMath::Ease(Input.SpeedCmPerSec / 100.0);
	// When the supporting sandal has turned across the new line of travel,
	// the free heel must pass its toe even at the bottom of the arc.
	// A stop may interrupt the transfer before the old support can lift.
	// Keep the outside clearance through that last catch as well.
	const bool bCatch = Input.BrakeLeftSec > 0.0 && !Input.Score.bTurnsOnBall &&
	                    (StandsCrossed(Input, Pass.Right, 0) || StandsCrossed(Input, Pass.Right, 1));
	if (bCatch)
	{
		Pass.Transfer = 1.0;
	}
	else if (Input.Score.bStarts && Input.Score.bTurning)
	{
		Pass.Transfer = 1.0 - MurimHeroMath::Ease((Input.SpeedCmPerSec - 150.0) / 100.0);
	}
	Pass.Low = FMath::Max(Pass.Shuffling, Pass.Transfer);
	Pass.WidthCm = bCatch ? 15.0 : PassCm + 3.0 * Pass.Transfer;
	return Pass;
}

/** How far a foot is free to move aside: not at all on the ground or just before it lands. */
double FreeToPass(const FMurimHeroFootGoal& Goal, const FSwingPass& Pass)
{
	if (!Goal.HeldBackCm.IsNearlyZero())
	{
		return 0.0;
	}
	// A foot catching up after a stop has no scheduled strike. Follow its actual height.
	const double Time = Goal.LandSec < 0.0 ? 1.0 : MurimHeroMath::Ease((Goal.LandSec - 0.015) / 0.065);
	return MurimHeroMath::Ease((Goal.LiftCm - 0.5) / (5.5 - 3.4 * Pass.Low)) * FMath::Max(Time, Pass.Transfer);
}

/** From the left ankle to the right one across the way she faces. Below zero while the legs cross. */
double AnkleGapCm(const FMurimHeroRig& Rig, const FVector (&Normals)[2], const FMurimHeroPrint (&Wanted)[2],
                  const FVector& Right)
{
	double Gap = 0.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector Ankle = Rig.Legs[Side].FootOf(Wanted[Side], Normals[Side]).GetLocation();
		Gap += (Side ? 1.0 : -1.0) * FVector::DotProduct(Ankle, Right);
	}
	return Gap;
}

/** When an obstacle interrupts the turn, finish passing the loaded ankle even after steering stops. */
double PassingShare(const FMurimHeroPoseInput& Input, const FMurimHeroRig& Rig, const FVector (&Normals)[2],
                    const FMurimHeroPrint (&Print)[2], bool bShared)
{
	if (Input.Score.bOnTreads || Input.Goals[0].bAtRim || Input.Goals[1].bAtRim)
	{
		return 0.0;
	}
	if (Input.Score.bTurning)
	{
		return 1.0;
	}
	if (Input.Score.bWalks)
	{
		return 0.0;
	}
	if (bShared)
	{
		return Input.BrakeLeftSec > 0.0 ? 1.0 : 0.0;
	}
	const FVector Right = Input.ComponentToWorld.InverseTransformVectorNoScale(
	    MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector());
	// Either foot may be across the centre line when they exchange support.
	if (FVector::DotProduct(Print[0].BallCm, Right) > 3.0 || FVector::DotProduct(Print[1].BallCm, Right) < -3.0)
	{
		return 1.0;
	}
	// A normal stride passes closer at speed than a shuffle at rest.
	const double Close = FMath::Lerp(8.0, 3.0, MurimHeroMath::Ease(Input.SpeedCmPerSec / GWalksCmPerSec));
	return MurimHeroMath::Ease((Close - AnkleGapCm(Rig, Normals, Print, Right)) / 2.0);
}

/** Takes one ankle towards its place beside the other leg, as far as the way there is clear. */
void EaseAnkleRoom(const FMurimHeroFootGoal& Goal, double WantCm, double Dt, double& InOutCm, double& InOutSpeed)
{
	constexpr double HalfLifeSec = 0.011;
	double Off = InOutCm - WantCm;
	MurimHeroMath::DecaySpring(Off, InOutSpeed, HalfLifeSec, Dt);
	// Do not store motion behind a post. On clearing its edge the
	// swing must build up from the position the player actually saw.
	InOutCm = FMath::Clamp(WantCm + Off, 0.0, Goal.OutwardRoomCm);
	if (WantCm + Off > Goal.OutwardRoomCm)
	{
		InOutSpeed = FMath::Min(0.0, InOutSpeed);
	}
}

/** A settling step rises clear before travelling across the ground. */
double ClearOfGround(const FMurimHeroFootGoal& Goal, const FSwingPass& Pass)
{
	// The idle flag can change twice while caught against a post.
	// Follow the actual slowing of the body through that transition.
	const double LiftOffCm = 0.6 + Pass.Shuffling * 0.1;
	return MurimHeroMath::Ease((Goal.LiftCm - LiftOffCm) / (4.0 - 2.0 * Pass.Low));
}
} // namespace

void FMurimHeroPoser::Init(const FMurimHeroRig& InRig)
{
	Rig = InRig;
	Target = Rig.RefLocal;
	Scratch = Rig.RefLocal;
	Earlier = Rig.RefLocal;
	NextPose = Rig.RefLocal;
	Posed = Rig.RefLocal;
	LastPosed = Rig.RefLocal;
	OlderPosed = Rig.RefLocal;
	FinalLocal = Rig.RefLocal;
	Component = Rig.RefComponent;
	Carries.Init(FCarry{}, Rig.Num());
	PosesSeen = 0;
	PelvisCm = PelvisSpeed = 0.0;
	BehindCm = BehindSpeed = FVector::ZeroVector;
	bBodyKnown = false;
	ShiftCm = ShiftSpeed = FVector::ZeroVector;
	TurnRecovery = 0.0;
	RunSwing = 0.0;
	PalmTrail[0] = PalmTrail[1] = 0.0;
	HeelLean[0] = HeelLean[1] = HeelSpeed[0] = HeelSpeed[1] = 0.0;
	ToesUpDeg[0] = ToesUpDeg[1] = 0.0;
	ToesUpSpeed[0] = ToesUpSpeed[1] = 0.0;
	LastReachSq[0] = LastReachSq[1] = 0.0;
	KneeSpeed[0] = KneeSpeed[1] = 0.0;
	AnkleRoomCm[0] = AnkleRoomCm[1] = 0.0;
	AnkleRoomSpeed[0] = AnkleRoomSpeed[1] = 0.0;
	SandalCm[0] = SandalCm[1] = FVector::ZeroVector;
	FlatDeg[0] = FlatDeg[1] = 0.0;
	ChestLead = HeadLead = FMurimHeroLead{};
	LeftDeg = LastFacingDeg = 0.0;
	LastSharp = 1.0;
	LevelShare = LevelSpeed = 0.0;
	FallNow = FallSec = 0.0;
	Result = FMurimHeroPoseResult{};
	Hair.Init(Rig);
	ArmGuard.Init(Rig);
	BaseDirtyBones.Init(0, Rig.Num());
	Hair.MarkBones(Rig, BaseDirtyBones);
	if (Rig.Head != INDEX_NONE)
	{
		BaseDirtyBones[Rig.Head] = 1;
	}
	DirtyBones = BaseDirtyBones;
}

void FMurimHeroPoser::Mix(const FMurimHeroClipSet& Clips, const FMurimHeroScore& Score, bool bEarlier, FSampler Sampler,
                          TArray<FTransform>& Out)
{
	double Total = 0.0;
	double UpperTotal = 0.0;
	bool bFirst = true;
	bool bMixed = false;
	FQuat Trunk = FQuat::Identity;
	for (int32 Index = 0; Index < Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Score.Samples[Index];
		if (Sample.Clip == EMurimHeroClip::Count || !Clips.Has(Sample.Clip))
		{
			continue;
		}
		const double Time01 = bEarlier ? Sample.EarlierTime01 : Sample.Time01;
		TArray<FTransform>& To = bFirst ? Out : Scratch;
		if (To.Num() != Rig.Num())
		{
			To = Rig.RefLocal;
		}
		Sampler(Sample.Clip, Time01, To);
		if (const double Turned = Clips.FeetOf(Sample.Clip).TurnAt(Time01); Turned != 0.0 && Rig.Num() > 0)
		{
			// The movement model turns her, not the clip. The turn comes off the hips themselves: kept in the root, the
			// two halves of a pivot would fade out one by one and spin her round when the clip hands over.
			TakeOffTurn(Turned, To);
		}
		Total += Sample.Weight;
		UpperTotal += Sample.UpperWeight;
		if (bFirst)
		{
			bFirst = false;
			Trunk = Rig.TurnOf(Rig.TrunkFoot(), Out);
			continue;
		}
		const float Share = static_cast<float>(Sample.Weight / FMath::Max(Total, UE_SMALL_NUMBER));
		const float UpperShare = static_cast<float>(Sample.UpperWeight / FMath::Max(UpperTotal, UE_SMALL_NUMBER));
		Trunk = FQuat::Slerp(Trunk, Rig.TurnOf(Rig.TrunkFoot(), Scratch), UpperShare);
		bMixed = true;
		BlendIn(Rig, Scratch, FMixShare{Share, UpperShare, !Sample.bNotArms}, Out);
	}
	// The hips go over with the legs. What stands on them must not tip along with them.
	if (const int32 Bone = Rig.TrunkFoot(); bMixed && Bone != INDEX_NONE)
	{
		Out[Bone].SetRotation((Rig.TurnOf(Rig.Parents[Bone], Out).Inverse() * Trunk).GetNormalized());
	}
	if (bFirst)
	{
		Out = Rig.RefLocal;
	}
}

void FMurimHeroPoser::TakeOffTurn(double TurnedDeg, TArray<FTransform>& InOutLocal) const
{
	const FTransform Back = InOutLocal[0] * FTransform(MurimHeroMath::YawQuat(-TurnedDeg)) * InOutLocal[0].Inverse();
	for (int32 Bone = 1; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.Parents[Bone] == 0)
		{
			InOutLocal[Bone] *= Back;
		}
	}
}

/**
 * A clip that begins now has no earlier frame, yet most begin in full swing. Taken to stand still, it would move her on
 * top of the speed that the old pose passes on, and every joint would go twice as fast for one frame. The way it goes
 * next tells where it would have come from.
 */
void FMurimHeroPoser::FindEarlier(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler)
{
	Mix(Clips, Input.Score, true, Sampler, Earlier);
	FMurimHeroScore Next = Input.Score;
	bool bBegins = false;
	for (int32 Index = 0; Index < Next.SampleCount; ++Index)
	{
		FMurimHeroSample& Sample = Next.Samples[Index];
		bBegins |= Sample.AheadTime01 > 0.0;
		Sample.EarlierTime01 = Sample.AheadTime01 > 0.0 ? Sample.AheadTime01 : Sample.Time01;
	}
	if (!bBegins)
	{
		return;
	}
	Mix(Clips, Next, true, Sampler, NextPose);
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const FVector Turn = TurnBetween(Target[Bone].GetRotation(), NextPose[Bone].GetRotation());
		Earlier[Bone].SetRotation((FQuat::MakeFromRotationVector(-Turn) * Earlier[Bone].GetRotation()).GetNormalized());
		Earlier[Bone].AddToTranslation(Target[Bone].GetLocation() - NextPose[Bone].GetLocation());
	}
}

void FMurimHeroPoser::BeginCarry(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler)
{
	FindEarlier(Clips, Input, Sampler);
	const bool bMoving = PosesSeen > 1;
	const auto IsOfLeg = [this](int32 Bone)
	{
		const auto Has = [Bone](const FMurimHeroLeg& Leg)
		{ return Bone == Leg.Thigh || Bone == Leg.Calf || Bone == Leg.Foot || Bone == Leg.Ball; };
		return Rig.IsUsable() && (Has(Rig.Legs[0]) || Has(Rig.Legs[1]));
	};
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		FCarry& Carry = Carries[Bone];
		Carry.Turn = TurnBetween(Earlier[Bone].GetRotation(), LastPosed[Bone].GetRotation());
		Carry.Move = LastPosed[Bone].GetLocation() - Earlier[Bone].GetLocation();
		Carry.TurnSpeed = Carry.MoveSpeed = FVector::ZeroVector;
		const double Rad = Carry.Turn.Size();
		const double Least = Rig.OverHips[Bone] ? GUpperCarryHalfLifeSec + Rad * GUpperHalfLifePerRad
		                     : IsOfLeg(Bone)    ? Input.Score.LegHalfLifeSec
		                                        : 0.0;
		Carry.HalfLifeSec = FMath::Max3(Input.Score.BlendHalfLifeSec, Rad * GHalfLifePerRad, Least);
		if (bMoving)
		{
			const FVector Was = TurnBetween(OlderPosed[Bone].GetRotation(), LastPosed[Bone].GetRotation()) / LastDt;
			const FVector Will = TurnBetween(Earlier[Bone].GetRotation(), Target[Bone].GetRotation()) / Input.Dt;
			Carry.TurnSpeed = (Was - Will).GetClampedToMaxSize(GMaxCarrySpeed);
			Carry.MoveSpeed = ((LastPosed[Bone].GetLocation() - OlderPosed[Bone].GetLocation()) / LastDt -
			                   (Target[Bone].GetLocation() - Earlier[Bone].GetLocation()) / Input.Dt)
			                      .GetClampedToMaxSize(300.0);
		}
	}
}

void FMurimHeroPoser::ApplyCarry(double Dt)
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		FCarry& Carry = Carries[Bone];
		MurimHeroMath::DecaySpring(Carry.Turn, Carry.TurnSpeed, Carry.HalfLifeSec, Dt);
		MurimHeroMath::DecaySpring(Carry.Move, Carry.MoveSpeed, Carry.HalfLifeSec, Dt);
		Posed[Bone] = Target[Bone];
		Posed[Bone].SetRotation(
		    (FQuat::MakeFromRotationVector(Carry.Turn) * Target[Bone].GetRotation()).GetNormalized());
		Posed[Bone].SetLocation(Target[Bone].GetLocation() + Carry.Move);
	}
}

void FMurimHeroPoser::LevelHead(FTransform& Head, double YawDeg) const
{
	// Lean of the head away from upright, without its yaw.
	const FQuat Upright = MurimHeroMath::YawQuat(YawDeg - Rig.ForwardYawDeg) * Rig.RefComponent[Rig.Head].GetRotation();
	const FVector Up = (Head.GetRotation() * Upright.Inverse()).RotateVector(FVector::UpVector);
	const FQuat Back = FQuat::FindBetweenNormals(Up, FVector::UpVector);
	FVector Turn = Back.ToRotationVector() * LevelShare;
	Turn = Turn.GetClampedToMaxSize(FMath::DegreesToRadians(24.0));
	Head.SetRotation((FQuat::MakeFromRotationVector(Turn) * Head.GetRotation()).GetNormalized());
}

FQuat FMurimHeroPoser::LeanTurn(const FMurimHeroLeanNow& Lean, const FQuat& Face, double Share)
{
	const FVector Turn = Face.GetRightVector() * Lean.ForwardDeg - Face.GetForwardVector() * Lean.SideDeg;
	return FQuat::MakeFromRotationVector(Turn * FMath::DegreesToRadians(Share));
}

/** On top of the clip's own swing and seen from her ribs, so the arms keep time with her legs. */
void FMurimHeroPoser::BalanceArm(const FMurimHeroPoseInput& Input, int32 Side)
{
	const FMurimHeroLeanNow& Lean = Input.Lean;
	if (RunSwing == 0.0 || Input.bStalled)
	{
		PalmTrail[Side] = 0.0;
	}
	if (Lean.IsNone() && RunSwing == 0.0)
	{
		return;
	}
	const FQuat Ribs = Component[Rig.Chest].GetRotation() * Rig.RefComponent[Rig.Chest].GetRotation().Inverse() *
	                   MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
	const double Outward = Side == 0 ? -1.0 : 1.0;
	const double Outside = -Lean.ArmsDeg * Outward; // Above zero for the arm on the outside of the curve
	const double Balance = Outside > 0.0 ? Outside * GOpensPerDeg : FMath::Max(Outside * GTucksPerDeg, -GMostTuckDeg);
	const FVector Elbow =
	    Rig.LowerArms[Side] == INDEX_NONE
	        ? -Ribs.GetUpVector()
	        : Component[Rig.UpperArms[Side]].TransformVector(Posed[Rig.LowerArms[Side]].GetLocation());
	const double Back = -FVector::DotProduct(Elbow, Ribs.GetForwardVector());
	const double Down = -FVector::DotProduct(Elbow, Ribs.GetUpVector());
	const double BehindDeg = FMath::RadiansToDegrees(FMath::Atan2(Back, FMath::Max(Down, 1.0)));
	FollowThrough(Input, Side, BehindDeg);
	// Let the elbow come round the ribs on its way back, then pass close again.
	// Preserve the arc as she leans. Only the wall pullback can take it away.
	const double Free = 1.0 - MurimHeroMath::Ease(Lean.ArmBackDeg[Side] / GWallTakesArmDeg);
	const double Arc = GBackArcDeg * MurimHeroMath::Ease(RunSwing) * MurimHeroMath::Ease((BehindDeg - 8.0) / 32.0);
	const double Open = Balance + Arc * Free;
	if (Lean.IsNone() && Open == 0.0)
	{
		return;
	}
	const double Drive =
	    FMath::Max(0.0, Lean.ForwardDeg) * GDrivesPerDeg * MurimHeroMath::Ease(BehindDeg / GAllBehindDeg);
	const FQuat Swing(Ribs.GetRightVector(), FMath::DegreesToRadians(Drive + Lean.ArmBackDeg[Side]));
	// Open across the actual upper arm. Turning about the chest's forward axis
	// barely moves an elbow at the back of its swing and can turn a wrist under.
	const FVector Axis = FVector::CrossProduct(Swing.RotateVector(Elbow), Ribs.GetRightVector())
	                         .GetSafeNormal(UE_SMALL_NUMBER, Ribs.GetForwardVector());
	const FQuat Trail(Ribs.GetUpVector(), FMath::DegreesToRadians(Lean.PivotLagDeg));
	TurnBone(Component[Rig.UpperArms[Side]], Trail * FQuat(Axis, FMath::DegreesToRadians(Open * Outward)) * Swing);
	DirtyBones[Rig.UpperArms[Side]] = 1;
}

/** The shoulder is posed. Its children still have their local clip rotations, before the hand clearance check. */
void FMurimHeroPoser::FollowThrough(const FMurimHeroPoseInput& Input, int32 Side, double BehindDeg)
{
	const FMurimHeroLeanNow& Lean = Input.Lean;
	const int32 Shoulder = Rig.UpperArms[Side];
	const int32 Elbow = Rig.LowerArms[Side];
	const int32 Hand = Rig.Hands[Side];
	if (Elbow == INDEX_NONE || Hand == INDEX_NONE || Rig.Parents[Elbow] != Shoulder || Rig.Parents[Hand] != Elbow)
	{
		return;
	}
	// Both links in forearm space. Use the bend plane of the actual pose and lose leverage near full extension,
	// where a tiny change of pose could otherwise reverse the hinge.
	const FQuat Turn = Posed[Elbow].GetRotation();
	const FVector Upper = Turn.UnrotateVector(Posed[Elbow].GetLocation()).GetSafeNormal();
	const FVector Lower = Posed[Hand].GetLocation().GetSafeNormal();
	const FVector Hinge = FVector::CrossProduct(Upper, Lower);
	const double Low =
	    MurimHeroMath::Ease((FVector::DotProduct(Upper, Lower) - GNoFoldCos) / (GFullFoldCos - GNoFoldCos));
	const double Free = 1.0 - MurimHeroMath::Ease(Lean.ArmBackDeg[Side] / GWallTakesFoldDeg);
	const FVector PerDeg = Hinge * (FMath::DegreesToRadians(Free) / FMath::Max(0.35, Hinge.Size()));
	double LagDeg = 0.0;
	double PalmLagDeg = 0.0;
	if (PosesSeen > 1 && !Input.bStalled && RunSwing > 0.0)
	{
		// Both samples predate balance corrections. Work in collarbone space so turning the body adds no impulse.
		const FQuat Now = Posed[Shoulder].GetRotation();
		const FQuat Before = OlderPosed[Shoulder].GetRotation();
		const FVector Axis = (Now * Turn).RotateVector(Hinge.GetSafeNormal());
		const auto Delay = [&](const FVector& Swing, double Limit)
		{
			const double Rate = FMath::RadiansToDegrees(FVector::DotProduct(Swing, Axis)) / LastDt;
			const double Lag = Rate * GForearmDelaySec;
			return -MurimHeroMath::Ease(RunSwing) * Lag / FMath::Sqrt(1.0 + FMath::Square(Lag / Limit));
		};
		LagDeg = Delay(TurnBetween(Before, Now), GMostForearmLagDeg) * MurimHeroMath::Ease((BehindDeg - 2.0) / 22.0);
		// The hand trails the whole forearm past the hip and keeps swinging as the elbow folds in front.
		const FQuat OldArm = Before * OlderPosed[Elbow].GetRotation();
		PalmLagDeg = Delay(TurnBetween(OldArm, Now * Turn), GMostPalmLagDeg);
	}
	const FQuat Fold = FQuat::MakeFromRotationVector(PerDeg * (Low * (Lean.ElbowDeg[Side] + LagDeg)));
	Posed[Elbow].SetRotation((Turn * Fold).GetNormalized());
	// The palm already inherits the elbow's turn. Only the difference belongs at the wrist.
	PalmTrail[Side] += (PalmLagDeg - PalmTrail[Side]) * (1.0 - FMath::Pow(0.5, Input.Dt / GPalmHalfLifeSec));
	const double Wrist = Low * (Lean.HandDeg[Side] - Lean.ElbowDeg[Side]) + PalmTrail[Side];
	TurnBone(Posed[Hand], FQuat::MakeFromRotationVector(PerDeg * Wrist));
}

FQuat FMurimHeroPoser::FallTurn(int32 Bone, double FacingDeg) const
{
	double Swing = 0.0; // Forward about the way across her body
	double Open = 0.0;  // Away from her side
	double Outward = 1.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		// Each limb has its own slow rhythm, so left and right never fall into step.
		const double Beat = 2.0 * UE_DOUBLE_PI * FallSec * (Side == 0 ? 0.83 : 0.71) + Side * 2.3;
		if (Bone == Rig.UpperArms[Side])
		{
			Swing = 13.0 * FMath::Sin(Beat);
			Open = 9.0 + 8.0 * FMath::Sin(Beat * 0.77 + 0.9);
			Outward = Side == 0 ? -1.0 : 1.0;
		}
		else if (Bone == Rig.Legs[Side].Thigh)
		{
			Swing = 11.0 * FMath::Sin(Beat * 0.9 + 1.4);
		}
		else if (Bone == Rig.Legs[Side].Calf)
		{
			Swing = -9.0 * (1.0 + FMath::Sin(Beat * 0.9 + 0.5));
		}
	}
	if (!Rig.Lead.IsEmpty() && Bone == Rig.Lead[0])
	{
		Swing = 4.0 * FMath::Sin(2.0 * UE_DOUBLE_PI * FallSec * 0.47);
	}
	if (Swing == 0.0 && Open == 0.0)
	{
		return FQuat::Identity;
	}
	const FQuat Face = MurimHeroMath::YawQuat(FacingDeg);
	return FQuat(Face.GetRightVector(), -FMath::DegreesToRadians(Swing * FallNow)) *
	       FQuat(Face.GetForwardVector(), FMath::DegreesToRadians(Open * Outward * FallNow));
}

/**
 * Chest and head run ahead of her hips into a turn. Where it ends they arrive once and stay: carried past it by hips
 * that still come round, she would look off to the side and back again. So this is the lead while there is much left of
 * the turn, and what is left of it when that is less.
 */
static double StopWhereSheGoes(double AheadDeg, double Left, double Sharp)
{
	const double Side = AheadDeg < 0.0 ? -1.0 : 1.0;
	const double Size = FMath::Abs(AheadDeg);
	const double Room = Left * Side;
	if (Size < 1.0e-3 || Room <= 0.0)
	{
		return 0.0;
	}
	return Side * Size / FMath::Pow(1.0 + FMath::Pow(Size / Room, Sharp), 1.0 / Sharp);
}

void FMurimHeroLead::Follow(double WantDeg, double HalfLifeSec, const FMurimHeroPoseInput& Input)
{
	double Off = Input.bSnap ? 0.0 : Deg - WantDeg;
	Speed = Input.bSnap ? 0.0 : Speed;
	MurimHeroMath::DecaySpring(Off, Speed, HalfLifeSec, Input.Dt);
	Deg = WantDeg + Off;
}

double FMurimHeroLead::CarryOver(double SuddenDeg, double SuddenDegPerSec, const FMurimHeroPoseInput& Input)
{
	CarryDeg = Input.bSnap ? 0.0 : CarryDeg + SuddenDeg;
	CarrySpeed = Input.bSnap ? 0.0 : CarrySpeed + SuddenDegPerSec;
	MurimHeroMath::DecaySpring(CarryDeg, CarrySpeed, GNewWishHalfLifeSec, Input.Dt);
	return CarryDeg;
}

/** Eases what the trunk and the head do for the way she goes: the lead, the look and how level the head is. */
void FMurimHeroPoser::EaseLead(const FMurimHeroPoseInput& Input)
{
	if (Input.bSnap)
	{
		LevelSpeed = 0.0;
	}
	// She turns slower at a walk, so the model's lead is smaller there. Head and shoulders still go first.
	const double Walks = !Input.Score.bWalks
	                         ? 0.0
	                         : FMath::GetMappedRangeValueClamped(FVector2D(GWalksCmPerSec, GWalksCmPerSec + 60.0),
	                                                             FVector2D(1.0, 0.0), Input.SpeedCmPerSec);
	const double WantLead =
	    Input.TorsoLeadDeg * Input.Score.LeadShare * (1.0 + FMath::Lerp(GRunLeadsMore, GWalkLeadsMore, Walks));
	const double Sharp = FMath::Lerp(GRunArrivesAt, GWalkArrivesAt, Walks);
	const double Share = FMath::Lerp(Input.Score.bLeans ? GRunLooksAhead : 0.0, GLooksAhead, Walks);
	const auto Aim = [](const FVector2D& Leads, double Left, double Sharp)
	{
		const double Ribs = StopWhereSheGoes(Leads.X, Left, Sharp);
		return FVector2D(Ribs, StopWhereSheGoes(Ribs + Leads.Y, Left, Sharp));
	};
	// Another wish or gait moves the end of the turn at once. She goes on from where, and as fast as, the last had her.
	const double Turned = FRotator::NormalizeAxis(Input.FacingYawDeg - LastFacingDeg);
	const FVector2D Was(ChestLead.Deg, HeadLead.Deg);
	const FVector2D Goes = Was + FVector2D(ChestLead.Speed, HeadLead.Speed) * Input.Dt;
	const FVector2D ByLast = Aim(Goes, LeftDeg - Turned, LastSharp);
	const FVector2D ByThis = Aim(Goes, Input.TurnLeftDeg, Sharp);
	const FVector2D Went =
	    (ByLast - Aim(Was, LeftDeg, LastSharp)) - (ByThis - Aim(Was, Input.TurnLeftDeg + Turned, Sharp));
	const FVector2D Sudden = ByLast - ByThis;
	const FVector2D SuddenSpeed = Input.Dt > 0.0 ? Went / Input.Dt : FVector2D::ZeroVector;
	ChestLead.Follow(WantLead, FMath::Lerp(GRunChestHalfLifeSec, GWalkChestHalfLifeSec, Walks), Input);
	HeadLead.Follow(StopWhereSheGoes(ChestLead.Deg, Input.TurnLeftDeg, Sharp) * Share, GEyesHalfLifeSec, Input);
	const FVector2D Now = Aim(FVector2D(ChestLead.Deg, HeadLead.Deg), Input.TurnLeftDeg, Sharp);
	LeadDeg = Now.X + ChestLead.CarryOver(Sudden.X, SuddenSpeed.X, Input);
	LookDeg = Now.Y + HeadLead.CarryOver(Sudden.Y, SuddenSpeed.Y, Input) - LeadDeg;
	LeftDeg = Input.TurnLeftDeg;
	LastFacingDeg = Input.FacingYawDeg;
	LastSharp = Sharp;
	const double WantLevel =
	    FMath::GetMappedRangeValueClamped(FVector2D(0.0, 380.0), FVector2D(0.35, 0.75), Input.SpeedCmPerSec);
	double Off = Input.bSnap || PosesSeen <= 1 ? 0.0 : LevelShare - WantLevel;
	MurimHeroMath::DecaySpring(Off, LevelSpeed, GLevelHalfLifeSec, Input.Dt);
	LevelShare = WantLevel + Off;
}

void FMurimHeroPoser::Compose(const FMurimHeroPoseInput& Input)
{
	// The component may face another way than the movement model says. The root makes up the difference.
	const double ComponentYaw = MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	const double Facing = Input.FacingYawDeg - ComponentYaw;
	Posed[0] *= FTransform(MurimHeroMath::YawQuat(FRotator::NormalizeAxis(Facing - Rig.ForwardYawDeg)));
	EaseLead(Input);
	const bool bRuns = Input.Score.bPaces && !Input.Score.bWalks;
	const double Step = Input.Dt / GArmBlendSec;
	RunSwing = Input.bSnap ? 0.0 : FMath::Clamp(RunSwing + (bRuns ? Step : -Step), 0.0, 1.0);
	const FQuat Face = MurimHeroMath::YawQuat(Facing);
	const auto LeanBy = [&Input, &Face](double Share) { return LeanTurn(Input.Lean, Face, Share); };
	FTrunkTurn Trunk;
	Trunk.bLeans = Rig.IsUsable() && !Input.Lean.IsNone();
	Trunk.HipsLean = LeanBy(FMurimHeroRig::HipsLeanShare);
	Trunk.LeadStepDeg = Rig.Lead.IsEmpty() ? 0.0 : LeadDeg / Rig.Lead.Num();
	EaseFall(Input, FallNow, FallSec);
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		Component[Bone] = Parent == INDEX_NONE ? Posed[Bone] : Posed[Bone] * Component[Parent];
		if (FallNow > 0.0)
		{
			const FQuat Turn = FallTurn(Bone, Facing);
			if (!Turn.IsIdentity(0.0))
			{
				TurnBone(Component[Bone], Turn);
				DirtyBones[Bone] = 1;
			}
		}
		if (LeanHips(Rig, Bone, Posed[Bone].GetRotation(), Trunk, Component[Bone]) ||
		    TurnSpine(Rig, Bone, LeanBy, Trunk, Component[Bone]))
		{
			DirtyBones[Bone] = 1;
		}
		if (const int32 Side = UpperArmSide(Rig, Bone); Side != INDEX_NONE && Rig.IsUsable())
		{
			BalanceArm(Input, Side);
		}
		if (Bone == Rig.Head)
		{
			TurnBone(Component[Bone], MurimHeroMath::YawQuat(LookDeg) * Trunk.Below.Inverse());
			LevelHead(Component[Bone], Facing + LeadDeg + LookDeg);
		}
	}
}

double FMurimHeroPoser::PelvisAheadCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                      const FVector (&Normals)[2], double NowCm) const
{
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	double Lowest = NowCm - GMostAheadDropCm;
	double Ahead = NowCm;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Then = Wanted[Side];
		double Sinks = 0.0;
		if (Goal.bPlanted)
		{
			Sinks = ForHips[Side].HipsCm;
			Then.PitchDeg += ForHips[Side].HeelDeg;
			// As she rounds a corner the straight-line prediction is only good as far as the heel rise.
			const double AheadSec = JoggingTurn(Input) ? GHeelAheadSec : GPelvisAheadSec;
			// A sprint stop sheds almost half its speed over this horizon. At the
			// entry speed alone a reachable support looks too far behind her.
			double TravelSec = FMath::Min(Goal.StaySec, AheadSec);
			if (Input.BrakeLeftSec > 0.0)
			{
				const double Used = FMath::Min(TravelSec, Input.BrakeLeftSec);
				TravelSec = Used * (1.0 - 0.5 * Used / Input.BrakeLeftSec);
			}
			Then.BallCm -= Moves * TravelSec;
		}
		else // The hips do not come down on a knee that is passing under them
		{
			const double Now = Leg.FootOf(Then, Normals[Side]).GetLocation().Z;
			Lowest = FMath::Max(Lowest, Now + Leg.LengthCm() * GPassingReach - Hip.Z);
			if (Goal.LandSec < 0.0 || Goal.LandSec > GLandAheadSec)
			{
				continue;
			}
			// They do go down with a foot that is about to land on a lower step.
			Then.BallCm = Input.ComponentToWorld.InverseTransformPosition(Goal.LandCm) - Moves * Goal.LandSec;
		}
		if (FVector::DotProduct(Then.BallCm - Hip, Moves) < 0.0)
		{
			Then.PitchDeg = FMath::Min(Then.PitchDeg, GPushOffPitchDeg);
		}
		const FVector Ankle = Leg.FootOf(Then, Normals[Side]).GetLocation();
		const double Reach = FMath::Max(ReachCm(Side), ReachCm(Side, ForHips[Side].ReachCm));
		const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - FVector::DistSquared2D(Hip, Ankle)));
		Ahead = FMath::Min(Ahead, Ankle.Z + Tall - Hip.Z - Sinks);
	}
	return FMath::Max(Ahead, Lowest);
}

/** In a sharp turn the body leaves a foot that still stands. The hips lag behind a little before they go down for it.
 */
FVector FMurimHeroPoser::LagCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const
{
	FVector Lag = FVector::ZeroVector;
	const bool bJogs = JoggingTurn(Input);
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (!Input.Goals[Side].bPlanted)
		{
			continue;
		}
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Print = Wanted[Side];
		Print.BallCm -= Moves * (bJogs ? FMath::Min(Input.Goals[Side].StaySec, GJogLagAheadSec) : 0.0);
		const double Reach = ReachCm(Side);
		const double Down = FMath::Max(0.0, Component[Rig.Pelvis].GetLocation().Z - LowHipsCm) + GGoesDownCm;
		FMurimHeroLegSolve::LeanBesideHer(Leg, Hip - FVector(0.0, 0.0, Down), FVector::UpVector, Reach, Print);
		const FVector Ankle = Leg.FootOf(Print, FVector::UpVector).GetLocation();
		const FVector Off(Ankle.X - Hip.X, Ankle.Y - Hip.Y, 0.0);
		const double Tall = Hip.Z - Down - Ankle.Z;
		const double Near = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Tall * Tall));
		// It sets in gently over the last few centimetres of the leg.
		const double Eases = Input.SpeedCmPerSec * GLagEasesSec + UE_SMALL_NUMBER;
		const double Short = Off.Size() - Near;
		Lag += Off.GetSafeNormal() *
		       (Short < Eases ? FMath::Square(FMath::Max(0.0, Short + Eases)) / (4.0 * Eases) : Short);
	}
	return Lag.GetClampedToMaxSize(bJogs ? GJogLagCm : GMostLagCm);
}

FVector FMurimHeroPoser::WantedShiftCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const
{
	if (!Input.Score.bStanding)
	{
		return Turns(Input) || JoggingTurn(Input) ? LagCm(Input, Wanted) * OnLevel(Input) : FVector::ZeroVector;
	}
	FVector Off = FVector::ZeroVector;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		Off += 0.5 * (Wanted[Side].BallCm - Leg.PrintOf(Component[Leg.Foot], FVector::UpVector).BallCm);
	}
	Off.Z = 0.0;
	const double Share = MurimHeroMath::Ease((Off.Size() - GFreeShiftCm) / (GFullShiftCm - GFreeShiftCm));
	return (Off * Share).GetClampedToMaxSize(GMostShiftCm);
}

void FMurimHeroPoser::TranslatePelvis(const FVector& Offset)
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.UnderPelvis[Bone])
		{
			Component[Bone].AddToTranslation(Offset);
		}
	}
}

void FMurimHeroPoser::KeepHipsGoing(const FMurimHeroPoseInput& Input)
{
	const FVector Now = Input.ComponentToWorld.GetLocation();
	const bool bGround = !Input.Score.Feet[0].bAir && !Input.Score.Feet[1].bAir;
	if (Input.bSnap || Input.bStalled || !bGround || Input.Dt <= 0.0)
	{
		BehindCm = BehindSpeed = FVector::ZeroVector;
		bBodyKnown = false;
		BodyCm = Now;
		return;
	}
	const FVector Speed = (Now - BodyCm) / Input.Dt;
	if (bBodyKnown)
	{
		const FVector Sudden = BodySpeed - Speed;
		const FVector Along(Sudden.X, Sudden.Y, 0.0);
		const double MostUp = GBodyUpCmPerSec2 * Input.Dt;
		BehindSpeed += Along - Along.GetClampedToMaxSize(GBodyCmPerSec2 * Input.Dt);
		BehindSpeed.Z += Sudden.Z - FMath::Clamp(Sudden.Z, -MostUp, MostUp);
	}
	MurimHeroMath::DecaySpring(BehindCm, BehindSpeed, GBehindHalfLifeSec, Input.Dt);
	BehindCm = BehindCm.GetClampedToMaxSize(GMostBehindCm);
	BodyCm = Now;
	BodySpeed = Speed;
	bBodyKnown = Input.Goals[0].Hold >= 1.0 || Input.Goals[1].Hold >= 1.0; // Not the end of a fall
	TranslatePelvis(Input.ComponentToWorld.InverseTransformVectorNoScale(BehindCm));
}

void FMurimHeroPoser::ShiftHips(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2])
{
	const FVector Want = WantedShiftCm(Input, Wanted);
	FVector Off = Input.bSnap ? FVector::ZeroVector : ShiftCm - Want;
	ShiftSpeed = Input.bSnap ? FVector::ZeroVector : ShiftSpeed;
	const bool bLags = !Input.Score.bStanding && Want.SizeSquared() > ShiftCm.SizeSquared();
	const double ReturnSec = Jogs(Input) ? GJogReturnSec : GShiftHalfLifeSec;
	MurimHeroMath::DecaySpring(Off, ShiftSpeed, bLags ? GLagHalfLifeSec : ReturnSec, Input.Dt);
	ShiftCm = Want + Off;
	const FVector Ahead = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector();
	TranslatePelvis(ShiftCm - Input.ComponentToWorld.InverseTransformVectorNoScale(Ahead * Input.Lean.HipsBackCm));
}

/** How far the hips have to go up or down for this leg to be as long as in the clip, wherever its foot stands. */
double FMurimHeroPoser::ByOwnReachCm(int32 Side, const FMurimHeroPrint& Wanted, const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const FVector Ankle = Leg.FootOf(Wanted, Normal).GetLocation();
	const double Flat = FVector::DistSquared2D(Hip, Ankle);
	return Ankle.Z + FMath::Sqrt(FMath::Max(0.0, FMath::Square(ClipReachCm[Side]) - Flat)) - Hip.Z;
}

double FMurimHeroPoser::WantedPelvisCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                       const FVector (&Normals)[2]) const
{
	const double Left = Wanted[0].BallCm.Z - Input.Goals[0].LiftCm - Input.Goals[0].RollCm.Z;
	const double Right = Wanted[1].BallCm.Z - Input.Goals[1].LiftCm - Input.Goals[1].RollCm.Z;
	// Compared with where the clip has its feet, because a stair clip already stands on its own steps.
	double Off = 0.0;
	double Total = 0.0;
	double Higher[2] = {0.0, 0.0};
	const double Slopes = OnSlope(Input);
	const bool bCarries = CarriesThroughFlight(Input.Score);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FTransform& Foot = Component[Rig.Legs[Side].Foot];
		double Weight = 0.4 + Input.Goals[Side].Load;
		Higher[Side] = Wanted[Side].BallCm.Z - Rig.Legs[Side].PrintOf(Foot, FVector::UpVector).BallCm.Z;
		const bool bCounts = Input.Goals[Side].bPlanted || bCarries;
		if (Slopes > 0.0 && Input.Goals[Side].bPlanted)
		{
			Higher[Side] = FMath::Lerp(Higher[Side], ByOwnReachCm(Side, Wanted[Side], Normals[Side]), Slopes);
		}
		Higher[Side] *= bCounts ? 1.0 : 1.0 - OnLevel(Input);
		// Alone on a slab that lies a little higher or lower than she does, she stands as high over it as anywhere.
		Weight *= bCounts || !Input.Score.bWalks || !Input.Goals[1 - Side].bPlanted ? 1.0 : 1.0 - OnLevel(Input);
		Off += Higher[Side] * Weight;
		Total += Weight;
	}
	Off /= Total;
	// Standing between two levels she stays nearer the lower one.
	Off -= Input.Score.bStanding ? 0.25 * FMath::Abs(Higher[0] - Higher[1]) : 0.0;
	const double Hold = FMath::Min(Input.Goals[0].Hold, Input.Goals[1].Hold);
	double Want = FMath::Clamp(Off * Hold, -20.0, GMaxPelvisRiseCm);
	Want -= Input.Score.SinkCm;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Print = Wanted[Side];
		const FVector Ahead = MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector();
		if (!Input.Score.bStanding && FVector::DotProduct(Print.BallCm - Hip, Ahead) < 5.0)
		{
			Print.PitchDeg = FMath::Min(Print.PitchDeg, -24.0); // A trailing heel comes up before the hips go down
		}
		const FVector Ankle = Leg.FootOf(Print, Normals[Side]).GetLocation();
		const double Flat = FVector::DistSquared2D(Hip, Ankle);
		const double Reach = ReachCm(Side);
		const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Flat));
		Want = FMath::Min(Want,
		                  FMath::Lerp(Want, Ankle.Z + Tall - Hip.Z, Input.Goals[Side].Hold * Input.Goals[Side].Load));
	}
	Want = FMath::Min(Want, PelvisAheadCm(Input, Wanted, Normals, Want));
	// On level ground the clip already sets the height. Feet on different levels need more.
	const double Below =
	    FMath::Max(FMath::Abs(Left - Right), -FMath::Min(Left, Right)); // Also with both on a lower step
	const double Deepest = FMath::Min(GMaxPelvisDropCm, GLevelPelvisDropCm + 0.6 * Below);
	return FMath::Clamp(Want, -Deepest, GMaxPelvisRiseCm);
}

/** A spring can lag on stairs or in a corner. Keep the planted ankle within reach as the heel rises. */
void FMurimHeroPoser::LimitHipsForSupport(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                          const FVector (&Normals)[2])
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const bool bStep = Input.Score.bOnTreads || Wanted[Side].BallCm.Z <= -GHeelStepCm;
		if (!Goal.bPlanted || Goal.Hold < 1.0 || (!bStep && !JoggingTurn(Input)))
		{
			continue;
		}
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		const double Reach = FMurimHeroLegSolve::MaxReachCm(Leg);
		const auto Limit = [&](const FMurimHeroPrint& Print)
		{
			const FVector Ankle = Leg.FootOf(Print, Normals[Side]).GetLocation();
			const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - FVector::DistSquared2D(Ankle, Hip)));
			return Ankle.Z + Tall - Hip.Z;
		};
		const double Step = GHeelDegPerSec * Input.Dt;
		FMurimHeroPrint Mark = Wanted[Side];
		Mark.PitchDeg += FMath::Clamp(0.0, HeelLean[Side] - Step, HeelLean[Side] + Step);
		const double Level = Limit(Mark);
		Mark.PitchDeg = FMath::Max(FMurimHeroLegSolve::MostHeelUpDeg, Wanted[Side].PitchDeg + HeelLean[Side] - Step);
		const double High = FMath::Max(Level, Limit(Mark));
		if (!bStep && PelvisCm > High)
		{
			// Shift sideways just far enough to keep the planted ankle within reach.
			const FVector Ankle = Leg.FootOf(Mark, Normals[Side]).GetLocation();
			const double Tall = Hip.Z + PelvisCm - Ankle.Z;
			const double Near = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Tall * Tall));
			const FVector Gap(Ankle.X - Hip.X, Ankle.Y - Hip.Y, 0.0);
			const FVector Lag = Gap.GetSafeNormal() * FMath::Clamp(Gap.Size() - Near, 0.0, GMostLagCm);
			ShiftCm += Lag;
			TranslatePelvis(Lag);
			continue;
		}
		PelvisCm = FMath::Min(PelvisCm, FMath::Max(-GMaxPelvisDropCm, High));
	}
}

/** A cut can leave the support on the other side of the body. Pass it with the free leg.
 *  Measure at the ankles because the trailing sole can point almost straight down. */
void FMurimHeroPoser::SeparateSwing(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2],
                                    FMurimHeroPrint (&InOutWanted)[2])
{
	if (Input.bSnap)
	{
		AnkleRoomCm[0] = AnkleRoomCm[1] = AnkleRoomSpeed[0] = AnkleRoomSpeed[1] = 0.0;
		return;
	}
	const bool bRim = Input.Goals[0].bAtRim || Input.Goals[1].bAtRim;
	const double PassCm = bRim ? 0.0 : PassingWidthCm(Input);
	if (PassCm == 0.0 && AnkleRoomCm[0] == 0.0 && AnkleRoomCm[1] == 0.0)
	{
		return;
	}
	const FSwingPass Pass = SwingPass(Input, PassCm);
	const double Free[] = {FreeToPass(Input.Goals[0], Pass), FreeToPass(Input.Goals[1], Pass)};
	double Room = 0.0;
	if (PassCm > 0.0)
	{
		// This foot is free. Small differences between paving stones that
		// matter to a planted heel should not interrupt its sideways arc.
		constexpr double PavingCm = 4.0;
		const double Gap = AnkleGapCm(Rig, Normals, InOutWanted, Pass.Right);
		Room = FMath::Clamp(Pass.WidthCm - Gap, 0.0, FMurimHeroFootGoal::MaxPassCm) * OverPaving(Input, PavingCm);
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (!CanPass(Input, Side) || Input.Goals[Side].PushesOff())
		{
			AnkleRoomCm[Side] = AnkleRoomSpeed[Side] = 0.0;
			continue;
		}
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const double Want = Room * Free[Side] / FMath::Max(1.0, Free[0] + Free[1]);
		EaseAnkleRoom(Goal, Want, Input.Dt, AnkleRoomCm[Side], AnkleRoomSpeed[Side]);
		const double MoveCm = AnkleRoomCm[Side] * ClearOfGround(Goal, Pass);
		InOutWanted[Side].BallCm += Pass.Right * ((Side ? 1.0 : -1.0) * MoveCm);
	}
}

/** Where each free sandal wants to be. A wall can interrupt the turn and leave a foot still passing as she stops. */
void FMurimHeroPoser::SandalRoom(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2],
                                 const FMurimHeroPrint (&Print)[2], FVector (&OutBy)[2]) const
{
	OutBy[0] = OutBy[1] = FVector::ZeroVector;
	const bool Free[] = {CanPass(Input, 0), CanPass(Input, 1)};
	if (!Free[0] && !Free[1])
	{
		return;
	}
	const bool bShared = Free[0] && Free[1];
	const double Pass = PassingShare(Input, Rig, Normals, Print, bShared);
	if (Pass == 0.0)
	{
		return;
	}
	// When a heel is still lifted over the support, account for the roll that will follow in SolveLeg.
	const auto Shoe = [&](int32 Side)
	{ return FSandal(Rig.Legs[Side], Print[Side], Normals[Side], bShared || Input.bSnap ? 0.0 : HeelLean[Side]); };
	const FSandal Shoes[] = {Shoe(0), Shoe(1)};
	const FVector Step = SandalStep(Input, Shoes, bShared);
	if (Step.IsZero())
	{
		return;
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		// A foot that a wall holds back has no room to give.
		if (Free[Side] && Goal.HeldBackCm.IsNearlyZero())
		{
			const FVector By = Side ? Step : -Step;
			const double Share = bShared && !Input.bSnap ? FreeKnee(Rig.Legs[Side], LastReachSq[Side]) : 1.0;
			OutBy[Side] = Shoes[Side].WithinBody(By, bShared, Goal.LiftCm) * (Share * Pass);
		}
	}
}

/** The room can be gone from one frame to the next, at a wall or as the turn ends. The foot takes a few to follow. */
void FMurimHeroPoser::ClearSandals(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2],
                                   FMurimHeroPrint (&InOutWanted)[2])
{
	FVector By[2];
	SandalRoom(Input, Normals, InOutWanted, By);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (!CanPass(Input, Side))
		{
			SandalCm[Side] = FVector::ZeroVector; // A planted sole stays where it is
			continue;
		}
		const FVector Change = By[Side] - SandalCm[Side];
		SandalCm[Side] += Input.bSnap ? Change : Change.GetClampedToMaxSize(GSandalCmPerSec * Input.Dt);
		InOutWanted[Side].BallCm += SandalCm[Side];
	}
}

void FMurimHeroPoser::PlaceFeet(const FMurimHeroPoseInput& Input)
{
	// Fade into and out of the shorter backswing even when the direction changes at full extension.
	const double Step = Input.Score.bTurning ? Input.Dt / GRecoveryBlendSec : -Input.Dt / GRecoveryExitSec;
	TurnRecovery = Input.bSnap ? 0.0 : FMath::Clamp(TurnRecovery + Step, 0.0, 1.0);
	FMurimHeroPrint Wanted[2];
	FVector Normals[2];
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		ClipReachCm[Side] = FVector::Dist(Component[Leg.Thigh].GetLocation(), Component[Leg.Foot].GetLocation());
		OwnReachCm[Side] = ClipReachCm[Side] * OnLevel(Input);
	}
	const FQuat ToComponent = Input.ComponentToWorld.GetRotation().Inverse();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const FMurimHeroPrint InClip = Rig.Legs[Side].PrintOf(Component[Rig.Legs[Side].Foot], FVector::UpVector);
		Wanted[Side] = WantedPrint(Input, Side, InClip, FlatDeg[Side]);
		Normals[Side] = FMath::Lerp(FVector::UpVector, ToComponent.RotateVector(Goal.Normal), Goal.Hold)
		                    .GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	}
	SeparateSwing(Input, Normals, Wanted);
	ClearSandals(Input, Normals, Wanted);
	ShiftHips(Input, Wanted);
	const double Want = WantedPelvisCm(Input, Wanted, Normals);
	if (Input.bSnap)
	{
		PelvisCm = Want;
		PelvisSpeed = 0.0;
	}
	double Off = PelvisCm - Want;
	PelvisSpeed -= Input.Score.SinksCmPerSec;
	MurimHeroMath::DecaySpring(Off, PelvisSpeed,
	                           Off > 0.0                                              ? 0.025
	                           : Turns(Input) && Input.SpeedCmPerSec < GWalksCmPerSec ? 0.035
	                                                                                  : 0.06,
	                           Input.Dt);
	PelvisCm = FMath::Clamp(Want + Off, -GMaxPelvisDropCm, GMaxPelvisRiseCm);
	KeepHipsGoing(Input);
	LimitHipsForSupport(Input, Wanted, Normals);
	TranslatePelvis(FVector(0.0, 0.0, PelvisCm));
	SolveLeg(Input, 0, Wanted[0], Normals[0]);
	SolveLeg(Input, 1, Wanted[1], Normals[1]);
	MarkFeetDirty();
}

void FMurimHeroPoser::MarkFeetDirty()
{
	if (Rig.Pelvis != INDEX_NONE)
	{
		DirtyBones[Rig.Pelvis] = 1;
	}
	for (const FMurimHeroLeg& Leg : Rig.Legs)
	{
		DirtyBones[Leg.Thigh] = 1;
		DirtyBones[Leg.Calf] = 1;
		DirtyBones[Leg.Foot] = 1;
		for (const int32 Bone : Leg.Followers)
		{
			DirtyBones[Bone] = 1;
		}
	}
}

double FMurimHeroPoser::ReachCm(int32 Side, double OwnCm) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	return FMath::Clamp(OwnCm, FMurimHeroLegSolve::SoftReachCm(Leg), FMurimHeroLegSolve::StraightCm(Leg));
}

double FMurimHeroPoser::OnLevel(const FMurimHeroPoseInput& Input)
{
	return OverPaving(Input, Input.Score.bWalks ? GWalksOverCm : GOnePlaneCm);
}

double FMurimHeroPoser::OverPaving(const FMurimHeroPoseInput& Input, double ToleranceCm)
{
	const FMurimHeroFootGoal& Left = Input.Goals[0];
	const FMurimHeroFootGoal& Right = Input.Goals[1];
	const FVector Off = Right.Print.BallCm - Left.Print.BallCm;
	const double Step = FMath::Max(FMath::Abs(FVector::DotProduct(Off, Left.Normal)),
	                               FMath::Abs(FVector::DotProduct(Off, Right.Normal)));
	const double Tilt = 1.0 - FMath::Min(Left.Normal.Z, Right.Normal.Z);
	return Input.Score.bOnTreads
	           ? 0.0
	           : FMath::Clamp(2.0 - Step / ToleranceCm, 0.0, 1.0) * FMath::Clamp(2.0 - Tilt / GLevelTilt, 0.0, 1.0);
}

/** From a paved street that hardly falls to a real slope. There the legs and not the root say how high she stands. */
double FMurimHeroPoser::OnSlope(const FMurimHeroPoseInput& Input)
{
	const double Tilt = 1.0 - FMath::Min(Input.Goals[0].Normal.Z, Input.Goals[1].Normal.Z);
	return Input.Score.bStanding || Input.Score.bSprints
	           ? 0.0
	           : OnLevel(Input) * MurimHeroMath::Ease((Tilt - GLeastSlopeTilt) / (GSlopeTilt - GLeastSlopeTilt));
}

FMurimHeroPoser::FSoon FMurimHeroPoser::ReadAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input,
                                                  int32 Side, double Sec) const
{
	FSoon Read;
	const double Known = OnLevel(Input);
	for (int32 Index = 0; Index < Input.Score.SampleCount && Input.Dt > 0.0; ++Index)
	{
		const FMurimHeroSample& Sample = Input.Score.Samples[Index];
		if (!Clips.Has(Sample.Clip) || !Clips.FeetOf(Sample.Clip).bMeasured)
		{
			continue;
		}
		const FMurimHeroClipFeet& Feet = Clips.FeetOf(Sample.Clip);
		const bool bLoop = Clips.Fact(Sample.Clip).bLoop;
		const double Now = Sample.Time01;
		const double Went = bLoop ? FMath::Frac(Now - Sample.EarlierTime01 + 0.5) - 0.5 : Now - Sample.EarlierTime01;
		const double Later = Now + FMath::Max(0.0, Went) / Input.Dt * Sec;
		const double Then = bLoop ? FMath::Frac(Later) : FMath::Min(1.0, Later);
		const double Weight = Sample.Weight * Known;
		const double HeelDeg = Feet.PrintAt(Side, Then).PitchDeg - Feet.PrintAt(Side, Now).PitchDeg;
		Read.HipsCm += FMath::Min(0.0, Feet.HipsAt(Then) - Feet.HipsAt(Now)) * Weight;
		Read.HeelDeg += FMath::Min(0.0, HeelDeg) * Weight;
		Read.ReachCm += Feet.ReachAt(Side, Then) * Weight;
	}
	return Read;
}

void FMurimHeroPoser::LookAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input)
{
	LowHipsCm = 0.0;
	for (int32 Index = 0; Index < Input.Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Input.Score.Samples[Index];
		LowHipsCm += Sample.Weight * (Clips.Has(Sample.Clip) ? Clips.FeetOf(Sample.Clip).LowHipsCm : 0.0);
	}
	LowHipsCm -= FMath::Min(0.0, Input.Score.SinkCm);
	const double Fades = FMath::Pow(0.5, Input.Dt / GSoonHalfLifeSec);
	const auto Look = [&](int32 Side, double Sec, FSoon& Soon, FSoon& Old)
	{
		// The next clip knows nothing of a step that is under way. What the last one was about to do fades.
		Old = Input.bSnap ? FSoon{} : Input.Score.bNewSource ? Soon : Old;
		Old.HipsCm *= Fades;
		Old.HeelDeg *= Fades;
		Soon = ReadAhead(Clips, Input, Side, FMath::Min(Input.Goals[Side].StaySec, Sec));
		Soon.HipsCm = FMath::Min(Soon.HipsCm, Old.HipsCm);
		Soon.HeelDeg = FMath::Min(Soon.HeelDeg, Old.HeelDeg);
	};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Look(Side, GPelvisAheadSec, ForHips[Side], OldForHips[Side]);
		Look(Side, GHeelAheadSec, ForHeel[Side], OldForHeel[Side]);
	}
}

void FMurimHeroPoser::EaseReach(int32 Side, const FVector& Hip, const FVector& Normal, double Share,
                                FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	// Near full stretch a knee straightens faster and faster. A foot in the air can arrive there gently.
	const FVector Off = Leg.FootOf(InOutPrint, Normal).GetLocation() - Hip;
	const double Far = Off.Size();
	const double From = Leg.LengthCm() * 0.92;
	const double Room = FMurimHeroLegSolve::SoftReachCm(Leg) - From;
	if (Far > From)
	{
		// As far as the clip itself stretches the leg it is gentle already.
		const double Eased =
		    FMath::Max(From + Room * (1.0 - FMath::Exp((From - Far) / Room)), FMath::Min(Far, OwnReachCm[Side]));
		InOutPrint.BallCm += Off * ((Eased / Far - 1.0) * Share);
	}
}

/** Once the toes are clear, let the knee fold instead of trailing a straight leg along the old line of travel. */
void FMurimHeroPoser::RecoverHeel(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                                  FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	// A foot can lose its hold just before the clip releases it. It still has to finish pushing off.
	const FMurimHeroFootPlan& Plan = Input.Score.Feet[Side];
	if (TurnRecovery <= 0.0 || Input.Score.bWalks || Plan.bPlant || Plan.bAir || Goal.bAtRim || Goal.LiftCm <= 0.0)
	{
		return;
	}
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector Off = Leg.FootOf(InOutPrint, Normal).GetLocation() - Component[Leg.Thigh].GetLocation();
	const FVector Ahead = Input.ComponentToWorld.InverseTransformVectorNoScale(
	    MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector());
	// Ease out the extra reach behind the hip, keeping the room between the two feet as they pass.
	const double Excess = -FVector::DotProduct(Off, Ahead) - GStartFolding * Leg.LengthCm();
	if (Excess <= 0.0)
	{
		return;
	}
	const double Room = (GMostBehindHip - GStartFolding) * Leg.LengthCm();
	const double Draw = Excess - Room * (1.0 - FMath::Exp(-Excess / Room));
	const double Free = MurimHeroMath::Ease(Goal.LiftCm / GClearForRecoveryCm) * OverPaving(Input, 4.0) *
	                    MurimHeroMath::Ease(TurnRecovery);
	InOutPrint.BallCm += (Ahead + FVector::UpVector * 0.2) * (Draw * Free);
}

void FMurimHeroPoser::LevelToes(const FMurimHeroPoseInput& Input, int32 Index, double HeightCm, const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Index];
	// The toe joint gives as the heel comes up, so the toes lie along the ground instead of going through it.
	FTransform& Ball = Component[Leg.Ball];
	const double Pitch = Leg.ToePitchDeg(Ball.GetRotation(), Normal);
	const double Lowest =
	    -FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(HeightCm / FMurimHeroRig::ToeAheadCm, 0.0, 1.0)));
	// A foot folded up behind her has its toes past the vertical. Nothing bends those until they reach the ground.
	const double DeepCm = -FMurimHeroRig::ToeAheadCm * FMath::Sin(FMath::DegreesToRadians(Pitch)) - HeightCm;
	const double Reaches = MurimHeroMath::Ease(DeepCm / GToesFeelGroundCm);
	const double Counts = FMath::Lerp(1.0, Reaches, MurimHeroMath::Ease((-90.0 - Pitch) / GPastVerticalDeg));
	const double Needs = FMath::Clamp(Lowest - Pitch, 0.0, GMostToeBendDeg) * Counts * Input.Goals[Index].Hold;
	// The ground lets go of them all at once as the foot lifts. They take a moment to turn and swing back.
	double& Bend = ToesUpDeg[Index];
	double& Speed = ToesUpSpeed[Index];
	const double Last = Input.bSnap ? 0.0 : Bend;
	const double Ends = -FMath::Min(GToesBackDegPerSec, FMath::Sqrt(2.0 * GToesDegPerSec2 * Last));
	const double Free = Last + FMath::Max(Ends, (Input.bSnap ? 0.0 : Speed) - GToesDegPerSec2 * Input.Dt) * Input.Dt;
	const double Give = FMath::Max(Needs, FMath::Min(Free, GMostToeBendDeg));
	Speed = Input.bSnap || Input.Dt <= 0.0 ? 0.0 : (Give - Last) / Input.Dt;
	Bend = Give;
	if (Give <= 0.0)
	{
		return;
	}
	const FVector Side =
	    (Component[Leg.Foot].GetRotation() * Leg.FlatFromFoot.Inverse()).RotateVector(FVector::RightVector);
	const FQuat Up(Side, -FMath::DegreesToRadians(Give));
	const FVector At = Ball.GetLocation();
	for (const int32 Bone : Leg.Followers)
	{
		if (Bone == Leg.Ball || Rig.Parents[Bone] == Leg.Ball)
		{
			Component[Bone].SetRotation((Up * Component[Bone].GetRotation()).GetNormalized());
			Component[Bone].SetLocation(At + Up.RotateVector(Component[Bone].GetLocation() - At));
		}
	}
}

double FMurimHeroPoser::PassingPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                        const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const double BodyZ = Input.ComponentToWorld.GetLocation().Z;
	FMurimHeroPrint Try = Print;
	// Over an edge with the foot kicked up there may be no room left between it and the hips. Then the toes come up.
	const auto Fits = [&](double PitchDeg)
	{
		Try.PitchDeg = PitchDeg;
		return FVector::Dist(Hip, Leg.FootOf(Try, Normal).GetLocation()) >= FMurimHeroLegSolve::MinReachCm(Leg);
	};
	double Pitch = Print.PitchDeg;
	if (Goal.UnderToesCm - BodyZ > Print.BallCm.Z - 1.0 && Pitch < GFlatEnoughDeg && !Fits(Pitch))
	{
		double Steep = Pitch;
		Pitch = GFlatEnoughDeg;
		for (int32 Halving = 0; Halving < 7; ++Halving)
		{
			const double Middle = 0.5 * (Steep + Pitch);
			(Fits(Middle) ? Pitch : Steep) = Middle;
		}
	}
	// Down a step the toes go first while the heel still has the upper one under it.
	// It looks ahead to where the ball will be, because a heel cannot come up at once.
	const bool bLands = Goal.LandSec >= 0.0 && Goal.LandSec < GHeelOverStepSec;
	const FVector Land = Input.ComponentToWorld.InverseTransformPosition(Goal.LandCm);
	const auto PlaneUnder = [&Normal](const FVector& At, const FVector& Through)
	{ return Through.Z - ((At.X - Through.X) * Normal.X + (At.Y - Through.Y) * Normal.Y) / FMath::Max(Normal.Z, 0.3); };
	// Both along the slope she walks on, which has tilted the foot already.
	const double Level = bLands ? FMath::Min(Print.BallCm.Z, PlaneUnder(Print.BallCm, Land)) : Print.BallCm.Z;
	const FVector Along = MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector();
	const FVector Heel = Print.BallCm - Along * FMurimHeroRig::HeelToBallCm;
	const double Step = Goal.UnderHeelCm - BodyZ - PlaneUnder(Heel, FVector(Print.BallCm.X, Print.BallCm.Y, Level));
	const double HeelUp = (Step + 0.5) / FMurimHeroRig::HeelToBallCm;
	if (Step > GHeelStepCm && Goal.Hold >= 1.0)
	{
		Pitch = FMath::Min(Pitch, -FMath::RadiansToDegrees(FMath::Asin(FMath::Min(HeelUp, 0.85))));
	}
	return Pitch;
}

double FMurimHeroPoser::HeelPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                     const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const double Reach = ReachCm(Side);
	FMurimHeroPrint Now = Print;
	Now.PitchDeg =
	    Goal.bPlanted ? FMath::Clamp(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg, 28.0) : Print.PitchDeg;
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	// A hair's breadth short of the ground is no reason to bring a heel up.
	const double Near = Reach + (Goal.bPlanted ? GShortByCm : 0.0);
	const bool bReached = Goal.bPlanted && Turns(Input) ? FMurimHeroLegSolve::LeanBesideHer(Leg, Hip, Normal, Near, Now)
	                                                    : FMurimHeroLegSolve::LeanToReach(Leg, Hip, Normal, Near, Now);
	if (!bReached && FVector::DotProduct(Now.BallCm - Hip, Moves) < 0.0)
	{
		// Left too far behind, as it lets go. The heel stays up, or the knee would snap straight in one frame.
		Now.PitchDeg = FMath::Min(Now.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg);
	}
	FMurimHeroPrint Then = Now;
	Then.BallCm -= Moves * FMath::Min(Goal.StaySec, GHeelAheadSec);
	if (!Goal.bPlanted)
	{
		return PassingPitchDeg(Input, Side, Now, Normal);
	}
	if (FVector::DotProduct(Then.BallCm - Hip, Moves) >= 0.0)
	{
		return Now.PitchDeg;
	}
	// The clip brings its heel up in time for its own step. Only what this one needs beyond that is added.
	Then.PitchDeg += ForHeel[Side].HeelDeg;
	const double Itself = Then.PitchDeg;
	const FVector HipThen = Hip + FVector(0.0, 0.0, ForHeel[Side].HipsCm);
	const double ReachThen = FMath::Max(Reach, ReachCm(Side, ForHeel[Side].ReachCm));
	const bool bReaches = FMurimHeroLegSolve::LeanToReach(Leg, HipThen, Normal, ReachThen, Then);
	const double Needs = bReaches ? Then.PitchDeg : FMath::Min(Itself, FMurimHeroLegSolve::MostHeelUpDeg);
	return FMath::Max(Now.PitchDeg + Needs - Itself, FMath::Min(Now.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg));
}

/** A foot in the air stays over the ground under it, however the leg bends or stretches. */
void FMurimHeroPoser::KeepOffGround(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
                                    FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const double Hang = -InOutPrint.PitchDeg - GMostToeBendDeg; // What the toe joint cannot give
	const double Room = FMurimHeroRig::ToeAheadCm * FMath::Sin(FMath::DegreesToRadians(FMath::Clamp(Hang, 0.0, 90.0)));
	InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, Wanted.BallCm.Z - Goal.LiftCm + Room * Goal.Hold);
	if (Goal.UnderToesCm > FMurimHeroFootGoal::NoGround && Goal.Hold >= 1.0)
	{
		// A leg at full stretch pulls the foot down as it follows. It may not lay a lifted one on the ground again.
		const double GroundZ = Goal.UnderToesCm - Input.ComponentToWorld.GetLocation().Z;
		const double Clear = FMath::Clamp(Wanted.BallCm.Z - GroundZ, 0.0, GStretchedClearCm);
		InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, GroundZ + FMath::Max(Room, Clear));
	}
}

/**
 * As the toes clear a riser the ground under them can fall a whole tread in one frame. Near full stretch even
 * another centimetre at the ankle can straighten the knee at once. Limit extension at the joint, after the heel
 * has turned, and let the leg finish reaching as it lands. This never lowers a foot or moves one in support.
 */
void FMurimHeroPoser::EaseOverEdge(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                                   FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const bool bOverEdge = FMath::Max(Goal.UnderHeelCm, Goal.UnderToesCm) > Goal.LandCm.Z + GStepBelowCm;
	if (Input.bSnap || LastReachSq[Side] <= 0.0 || Goal.Hold < 1.0 || Goal.LandSec < 0.0 ||
	    (!Input.Score.bOnTreads && !bOverEdge))
	{
		return;
	}
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector ToAnkle = Leg.FootOf(InOutPrint, Normal).GetLocation() - Component[Leg.Thigh].GetLocation();
	const double Rate = Input.Score.bWalks     ? GWalkExtendDegPerSec
	                    : Input.Score.bSprints ? GSprintExtendDegPerSec
	                                           : GJogExtendDegPerSec;
	// The law of cosines, with zero degrees at a straight knee.
	const double Base = FMath::Square(Leg.ThighCm) + FMath::Square(Leg.CalfCm);
	const double Twice = 2.0 * Leg.ThighCm * Leg.CalfCm;
	const double Last = FMath::Acos(FMath::Clamp((LastReachSq[Side] - Base) / Twice, -1.0, 1.0));
	const double Next = FMath::Max(0.0, Last - FMath::DegreesToRadians(Rate * Input.Dt));
	const double Soft = FMurimHeroLegSolve::SoftReachCm(Leg);
	const double MaxSq = FMath::Min(Base + Twice * FMath::Cos(Next), Soft * Soft);
	if (ToAnkle.SizeSquared() <= MaxSq)
	{
		return;
	}
	const double Length = ToAnkle.Size();
	const double Far = FMath::Min(Length, Input.Score.bWalks ? FMurimHeroLegSolve::MaxReachCm(Leg) : Soft);
	const double Share = FMath::Min(1.0, Goal.LandSec / GFinishReachingSec);
	const double Reach = FMath::Lerp(Far, FMath::Sqrt(MaxSq), Share);
	FVector Move = ToAnkle * (Reach / Length - 1.0);
	Move.Z = FMath::Max(0.0, Move.Z);
	InOutPrint.BallCm += Move;
}

/** A leg that strikes all but straight buckles as her weight comes on it. At a run it is bent by then, as in the clips.
 */
void FMurimHeroPoser::BendForStrike(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                                    FMurimHeroPrint& InOutPrint) const
{
	const double LandSec = Input.Goals[Side].LandSec;
	if (LandSec < 0.0 || LandSec > GReadySec || Input.Score.bWalks || Input.SpeedCmPerSec < GWalksCmPerSec)
	{
		return;
	}
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector Off = Leg.FootOf(InOutPrint, Normal).GetLocation() - Component[Leg.Thigh].GetLocation();
	const double Far = Off.Size();
	const double Ready = FMath::Sqrt(FMath::Square(Leg.ThighCm) + FMath::Square(Leg.CalfCm) +
	                                 2.0 * Leg.ThighCm * Leg.CalfCm * FMath::Cos(GReadyKneeRad));
	const double From = Ready - GReadyRoomCm;
	if (Far > From)
	{
		const double Eased = From + GReadyRoomCm * (1.0 - FMath::Exp((From - Far) / GReadyRoomCm));
		const double Share = OnLevel(Input) * MurimHeroMath::Ease(2.0 * (1.0 - LandSec / GReadySec));
		InOutPrint.BallCm += Off * ((FMath::Max(Eased, FMath::Min(Far, OwnReachCm[Side])) / Far - 1.0) * Share);
	}
}

/** In radians, with zero at a straight one. */
double FMurimHeroPoser::KneeAt(const FMurimHeroLeg& Leg, double ReachSq) const
{
	const double Base = FMath::Square(Leg.ThighCm) + FMath::Square(Leg.CalfCm);
	return FMath::Acos(FMath::Clamp((ReachSq - Base) / (2.0 * Leg.ThighCm * Leg.CalfCm), -1.0, 1.0));
}

void FMurimHeroPoser::BrakeKnee(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal, double GroundZ,
                                FMurimHeroPrint& InOutPrint) const
{
	if (Input.bSnap || LastReachSq[Side] <= 0.0 || Input.Dt <= 0.0)
	{
		return;
	}
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector ToAnkle = Leg.FootOf(InOutPrint, Normal).GetLocation() - Component[Leg.Thigh].GetLocation();
	const double Far = ToAnkle.Size();
	const double Last = KneeAt(Leg, LastReachSq[Side]);
	const double Next = KneeAt(Leg, Far * Far);
	// As fast as it can still stop from, and no more of a jolt than that on the way.
	const double Jolt = GKneeRadPerSec2 * Input.Dt;
	const double Stops = FMath::Sqrt(0.25 * Jolt * Jolt + 2.0 * GKneeRadPerSec2 * Last) - 0.5 * Jolt;
	const double Least = Last - Input.Dt * FMath::Min(Stops, FMath::Max(0.0, Jolt - KneeSpeed[Side]));
	// A stretched one cannot fold at once either.
	// In the air there is time to come to rest in the fold as well.
	const double Folds =
	    !Input.Score.Feet[Side].bAir
	        ? UE_BIG_NUMBER
	        : FMath::Sqrt(0.25 * Jolt * Jolt + 2.0 * GKneeRadPerSec2 * FMath::Max(0.0, Next - Last)) - 0.5 * Jolt;
	const double Most =
	    Goal.bPlanted ? Next : Last + Input.Dt * FMath::Min(Folds, FMath::Max(0.0, KneeSpeed[Side] + Jolt));
	const double Knee = FMath::Max(Least, FMath::Min(Next, FMath::Max(Least, Most)));
	if (Knee == Next || Far < 1.0)
	{
		return;
	}
	const double Reach = FMath::Sqrt(FMath::Square(Leg.ThighCm) + FMath::Square(Leg.CalfCm) +
	                                 2.0 * Leg.ThighCm * Leg.CalfCm * FMath::Cos(Knee));
	const double Share = Goal.LandSec < 0.0 ? 1.0 : FMath::Min(1.0, Goal.LandSec / GFinishReachingSec);
	const double Lowest = FMath::Min(InOutPrint.BallCm.Z, GroundZ); // The ground wins
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	if (Goal.bPlanted && FVector::DotProduct(ToAnkle, Moves) >= 0.0)
	{
		// Down ahead of her and a little too far. It stays on the ground and comes down that much nearer.
		const double Level = ToAnkle.Size2D();
		const double Nearer = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - ToAnkle.Z * ToAnkle.Z));
		const double Pull = FMath::Clamp(Level - Nearer, 0.0, GNearerCm);
		InOutPrint.BallCm -= FVector(ToAnkle.X, ToAnkle.Y, 0.0) * (Pull / FMath::Max(Level, 1.0));
		return;
	}
	InOutPrint.BallCm += ToAnkle * ((Reach / Far - 1.0) * Share);
	InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, Lowest);
}

void FMurimHeroPoser::RollHeel(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                               FMurimHeroPrint& InOutPrint)
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const double LeanedDeg = ClearSeamDeg(Input, Goal, HeelPitchDeg(Input, Side, InOutPrint, Normal));
	const double Step = GHeelDegPerSec * Input.Dt;
	// A heel that came up to keep its foot in reach goes down again slowly once that has left the ground.
	// A heel clearing the last edge on the way down has to come back before the body lands on it.
	const bool bDown = Input.Score.bOnTreads && Goal.LandSec >= 0.0 && Goal.LandSec < GHeelOverStepSec &&
	                   Goal.LandCm.Z + GHeelStepCm < Input.ComponentToWorld.GetLocation().Z;
	const double MostBack = Goal.bPlanted || bDown ? GHeelDegPerSec : GHeelBackDegPerSec;
	const double Wants = LeanedDeg - InOutPrint.PitchDeg;
	const double Left = Wants - HeelLean[Side];
	// Up it goes as soon as it has to. Down again it gathers speed and loses it, or the foot would snap.
	const double Most = Goal.bPlanted ? GHeelDegPerSec2 : GFreeHeelDegPerSec2;
	const double Jolt = Most * Input.Dt;
	const double Stops = FMath::Sqrt(0.25 * Jolt * Jolt + 2.0 * Most * FMath::Max(0.0, Left)) - 0.5 * Jolt;
	const double Back = FMath::Min3(MostBack, Stops, FMath::Max(0.0, HeelSpeed[Side]) + Jolt) * Input.Dt;
	const double Extra = Input.bSnap ? Wants : HeelLean[Side] + FMath::Clamp(Left, -Step, Back);
	HeelSpeed[Side] = Input.bSnap || Input.Dt <= 0.0 ? 0.0 : (Extra - HeelLean[Side]) / Input.Dt;
	HeelLean[Side] = Extra;
	InOutPrint.PitchDeg += HeelLean[Side];
	if (Goal.bComesBack && !Input.bSnap)
	{
		// The clip would have it down already. The sole levels out on the way instead of at once.
		const double Last = Result.Prints[Side].PitchDeg;
		const double Turn = GComesBackDegPerSec * Input.Dt;
		InOutPrint.PitchDeg = FMath::Clamp(InOutPrint.PitchDeg, Last - Turn, Last + Turn);
	}
}

void FMurimHeroPoser::SolveLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
                               const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	FMurimHeroPrint Print = Wanted;
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const FVector Ankle = Leg.FootOf(Print, Normal).GetLocation();
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	double FoldCm = 0.0;
	if (!Goal.bPlanted)
	{
		FoldCm = FoldUnderHipCm(Leg, Hip, Ankle);
		Print.BallCm.Z -= FoldCm;
		// Comes in after the lift and is gone again before the strike, so it never moves a foot at either end.
		Softness[Side] = FMath::Min(1.0 - Goal.Load, Softness[Side] + Input.Dt * GSoftenPerSec);
		EaseReach(Side, Hip, Normal, Softness[Side], Print);
		KeepOffGround(Input, Side, Wanted, Print);
	}
	else
	{
		Softness[Side] = HangCm[Side] = 0.0;
	}
	RollHeel(Input, Side, Normal, Print);
	if (!Goal.bPlanted)
	{
		// One that lifts off behind her gives way at once, or the knee would snap straight as she draws away from it.
		const FVector Away = Leg.FootOf(Print, Normal).GetLocation() - Hip;
		if (FVector::DotProduct(Away, Moves) < 0.0)
		{
			Print.BallCm +=
			    Away * (FMath::Min(1.0, ReachCm(Side) / FMath::Max(Away.Size(), 1.0)) - 1.0) * OnLevel(Input);
		}
		RecoverHeel(Input, Side, Normal, Print);
		EaseOverEdge(Input, Side, Normal, Print);
		BendForStrike(Input, Side, Normal, Print);
		BrakeKnee(Input, Side, Normal, Input.Score.Feet[Side].bAir ? -UE_BIG_NUMBER : Wanted.BallCm.Z - Goal.LiftCm,
		          Print);
		ClearHangingToes(Input, Goal, HangCm[Side], Print);
	}
	const FMurimHeroPrint Meant = Print;
	const FVector Off = Leg.FootOf(Print, Normal).GetLocation() - Hip;
	if (Goal.bPlanted && Off.Size() > FMath::Max(FMurimHeroLegSolve::MaxReachCm(Leg), ReachCm(Side)) + GShortByCm)
	{
		BrakeKnee(Input, Side, Normal, Wanted.BallCm.Z,
		          Print); // It cannot stand there any more, or not yet. No reason to lock the knee
	}
	FMurimHeroLegSolve::Apply(Rig, Leg, Leg.FootOf(Print, Normal), Posed, Component);
	const double ReachSq = FVector::DistSquared(Hip, Component[Leg.Foot].GetLocation());
	KneeSpeed[Side] = Input.bSnap || LastReachSq[Side] <= 0.0 || Input.Dt <= 0.0
	                      ? 0.0
	                      : (KneeAt(Leg, ReachSq) - KneeAt(Leg, LastReachSq[Side])) / Input.Dt;
	LastReachSq[Side] = ReachSq;
	LevelToes(Input, Side, Print.BallCm.Z - GroundUnderToesCm(Input, Goal, Wanted.BallCm.Z, FoldCm), Normal);
	ReportLeg(Input, Side, Meant, Normal);
}

/** Measures the foot that was really made, in the world, instead of repeating the goal. */
void FMurimHeroPoser::ReportLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation(); // Bending the leg leaves it where it is
	const double MostCm = FMath::Max(FMurimHeroLegSolve::MaxReachCm(Leg), ReachCm(Side));
	const bool bReached = FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()) <= MostCm + GShortByCm;
	const FMurimHeroPrint Made = Leg.PrintOf(Component[Leg.Foot], Normal);
	Result.Prints[Side] = Made;
	Result.Prints[Side].BallCm = Input.ComponentToWorld.TransformPosition(Made.BallCm);
	Result.Prints[Side].YawDeg =
	    Made.YawDeg + MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	FMurimHeroPrint Tiptoe = Print;
	Tiptoe.PitchDeg = FMath::Min(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg);
	const double Far = FMath::Min(FVector::Dist(Hip, Leg.FootOf(Tiptoe, Normal).GetLocation()),
	                              FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()));
	Result.SlackCm[Side] = MostCm - Far;
	Result.bOutOfReach[Side] = Goal.bPlanted && !bReached;
	Result.bPlanted[Side] = Goal.bPlanted && bReached && Goal.Hold >= 1.0;
}

void FMurimHeroPoser::WriteFinalLocal()
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		const FTransform Local = !DirtyBones[Bone]      ? Posed[Bone]
		                         : Parent == INDEX_NONE ? Component[Bone]
		                                                : Component[Bone].GetRelativeTransform(Component[Parent]);
		if (ensureMsgf(Finite(Local), TEXT("The hero's pose is not finite at %s."), *Rig.Names[Bone].ToString()))
		{
			FinalLocal[Bone] = Local;
		}
	}
}

void FMurimHeroPoser::ReportReach(const FMurimHeroPoseInput& Input)
{
	const FQuat ToHer = MurimHeroMath::YawQuat(Input.FacingYawDeg).Inverse() * Input.ComponentToWorld.GetRotation();
	const auto At = [&](int32 Bone, double MoreCm)
	{
		return Bone == INDEX_NONE ? FVector::ZeroVector
		                          : ToHer.RotateVector(Component[Bone].GetLocation()) + FVector(MoreCm, 0.0, 0.0);
	};
	Result.Reach.FaceCm = At(Rig.Head, GFaceAheadCm);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector Hand = At(Rig.Hands[Side], GFingerAheadCm);
		const FVector Finger = At(Rig.Fingers[Side], GFingerAheadCm);
		Result.Reach.HandCm[Side] = Finger.X > Hand.X ? Finger : Hand;
		Result.Reach.KneeCm[Side] = At(Rig.Legs[Side].Calf, GKneeAheadCm);
	}
}

void FMurimHeroPoser::Evaluate(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler)
{
	if (Rig.Num() == 0 || (Input.Dt <= 0.0 && Result.bValid && !Input.bSnap))
	{
		return; // Paused: the last pose stands
	}
	Mix(Clips, Input.Score, false, Sampler, Target);
	if (Input.bSnap || PosesSeen == 0)
	{
		Carries.Init(FCarry{}, Rig.Num());
		PosesSeen = 0;
	}
	else if (Input.Score.bNewSource && Input.Dt > 0.0)
	{
		BeginCarry(Clips, Input, Sampler);
	}
	ApplyCarry(Input.Dt);
	Swap(OlderPosed, LastPosed);
	LastPosed = Posed;
	LastDt = FMath::Max(Input.Dt, 1.0e-3);
	++PosesSeen;

	if (DirtyBones.Num() == BaseDirtyBones.Num() && !DirtyBones.IsEmpty())
	{
		FMemory::Memcpy(DirtyBones.GetData(), BaseDirtyBones.GetData(), DirtyBones.Num());
	}
	Compose(Input);
	if (Input.bUseFeet && Rig.IsUsable())
	{
		LookAhead(Clips, Input);
		PlaceFeet(Input);
	}
	else
	{
		LastReachSq[0] = LastReachSq[1] = 0.0;
		TurnRecovery = 0.0;
	}
	ArmGuard.Step(Rig, Input.bSnap ? 0.0 : Input.Dt, Component, DirtyBones);
	Hair.Step(Rig, FMurimHeroHairInput{Input.ComponentToWorld, Input.WindCmPerSec2, Input.bSnap ? 0.0 : Input.Dt},
	          Posed, Component);
	WriteFinalLocal();
	ReportReach(Input);
	Result.bScorePlanted[0] = Input.Score.Feet[0].WantsGround();
	Result.bScorePlanted[1] = Input.Score.Feet[1].WantsGround();
	Result.bValid = true;
}
