#include "Camera/MurimGhostCamera.h"
#include "Camera/CameraComponent.h"
#include "Components/SphereComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "MurimCoreMath.h"
#include "MurimGhostCameraModel.h"
#include "World/MurimCityFallbackDataActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
constexpr double MaxGhostSweepChunkCm = 900.0;
constexpr int32 MaxNearestConnectorProbes = 24;

bool HasManualCameraInput(const FMurimGhostCameraInput& Input)
{
	return Input.ForwardAxis != 0 || Input.RightAxis != 0 || Input.UpAxis != 0 ||
	       FMath::Abs(Input.MouseDeltaXCounts) > 1e-9 || FMath::Abs(Input.MouseDeltaYCounts) > 1e-9;
}

struct FAirGraphNode
{
	FVector PosCm = FVector::ZeroVector;
	FString NodeKey;
	FString TieId;
	bool bIsFromNode = false;
	TArray<int32> Neighbors;
};

void AddUndirectedEdge(TArray<FAirGraphNode>& Nodes, int32 A, int32 B)
{
	if (A == B || !Nodes.IsValidIndex(A) || !Nodes.IsValidIndex(B))
	{
		return;
	}
	Nodes[A].Neighbors.AddUnique(B);
	Nodes[B].Neighbors.AddUnique(A);
}

int32 SelectNextDijkstraNode(const TArray<FAirGraphNode>& Nodes, const TArray<double>& Dist,
                             const TArray<bool>& Visited)
{
	int32 Best = INDEX_NONE;
	for (int32 i = 0; i < Nodes.Num(); ++i)
	{
		if (Visited[i] || Dist[i] >= 1e17)
		{
			continue;
		}
		const bool bShorter = (Best == INDEX_NONE) || (Dist[i] + 1e-3 < Dist[Best]);
		const bool bTieWin =
		    (Best != INDEX_NONE) && (FMath::Abs(Dist[i] - Dist[Best]) <= 1e-3) && (Nodes[i].TieId < Nodes[Best].TieId);
		if (bShorter || bTieWin)
		{
			Best = i;
		}
	}
	return Best;
}

bool ReconstructAirPath(const TArray<FAirGraphNode>& Nodes, const TArray<int32>& Parent, int32 StartIdx, int32 GoalIdx,
                        TArray<FVector>& OutChain)
{
	if (Parent[GoalIdx] == INDEX_NONE && GoalIdx != StartIdx)
	{
		return false;
	}
	OutChain.Reset();
	for (int32 Cur = GoalIdx; Cur != INDEX_NONE; Cur = Parent[Cur])
	{
		OutChain.Add(Nodes[Cur].PosCm);
		if (Cur == StartIdx)
		{
			break;
		}
	}
	Algo::Reverse(OutChain);
	return OutChain.Num() >= 2;
}

bool RunShortestPathDijkstra(const TArray<FAirGraphNode>& Nodes, int32 StartIdx, int32 GoalIdx,
                             TArray<FVector>& OutChain)
{
	const int32 N = Nodes.Num();
	TArray<double> Dist;
	TArray<int32> Parent;
	TArray<bool> Visited;
	Dist.Init(1e18, N);
	Parent.Init(INDEX_NONE, N);
	Visited.Init(false, N);
	Dist[StartIdx] = 0.0;

	for (int32 Iter = 0; Iter < N; ++Iter)
	{
		const int32 Best = SelectNextDijkstraNode(Nodes, Dist, Visited);
		if (Best == INDEX_NONE || Best == GoalIdx)
		{
			break;
		}
		Visited[Best] = true;
		for (int32 Next : Nodes[Best].Neighbors)
		{
			if (Visited[Next])
			{
				continue;
			}
			const double CandDist = Dist[Best] + FVector::Dist(Nodes[Best].PosCm, Nodes[Next].PosCm);
			const bool bBetter = (CandDist + 1e-3 < Dist[Next]) ||
			                     (FMath::Abs(CandDist - Dist[Next]) <= 1e-3 && Parent[Next] != INDEX_NONE &&
			                      Nodes[Best].TieId < Nodes[Parent[Next]].TieId);
			if (bBetter)
			{
				Dist[Next] = CandDist;
				Parent[Next] = Best;
			}
		}
	}

	return ReconstructAirPath(Nodes, Parent, StartIdx, GoalIdx, OutChain);
}

void ConnectLogicalAirJunctions(TArray<FAirGraphNode>& Nodes, const TMap<FString, TArray<int32>>& LogicalNodeBuckets,
                                TFunctionRef<bool(const FVector&, const FVector&)> IsClearFn)
{
	for (const TPair<FString, TArray<int32>>& Pair : LogicalNodeBuckets)
	{
		const TArray<int32>& Bucket = Pair.Value;
		if (Bucket.Num() < 2)
		{
			continue;
		}
		int32 HubIdx = Bucket[0];
		for (int32 Idx : Bucket)
		{
			if (Nodes[Idx].bIsFromNode)
			{
				HubIdx = Idx;
				break;
			}
		}
		for (int32 Idx : Bucket)
		{
			if (Idx == HubIdx)
			{
				continue;
			}
			if (FVector::DistSquared(Nodes[HubIdx].PosCm, Nodes[Idx].PosCm) <= 1.0 ||
			    IsClearFn(Nodes[HubIdx].PosCm, Nodes[Idx].PosCm))
			{
				AddUndirectedEdge(Nodes, HubIdx, Idx);
			}
		}
	}
}

void ConnectEndpointToNearestNodes(TArray<FAirGraphNode>& Nodes, int32 EndpointIdx, const FVector& EndpointPosCm,
                                   TFunctionRef<bool(const FVector&, const FVector&)> IsClearFn)
{
	TArray<int32> Candidates;
	Candidates.Reserve(FMath::Max(0, Nodes.Num() - 2));
	for (int32 i = 2; i < Nodes.Num(); ++i)
	{
		Candidates.Add(i);
	}
	Candidates.Sort(
	    [&](int32 A, int32 B)
	    {
		    const double DA = FVector::DistSquared(EndpointPosCm, Nodes[A].PosCm);
		    const double DB = FVector::DistSquared(EndpointPosCm, Nodes[B].PosCm);
		    if (FMath::Abs(DA - DB) > 1.0)
		    {
			    return DA < DB;
		    }
		    return Nodes[A].TieId < Nodes[B].TieId;
	    });

	int32 Connections = 0;
	for (int32 Idx : Candidates)
	{
		if (Connections >= MaxNearestConnectorProbes)
		{
			break;
		}
		if (IsClearFn(EndpointPosCm, Nodes[Idx].PosCm))
		{
			AddUndirectedEdge(Nodes, EndpointIdx, Idx);
			++Connections;
		}
	}
}
} // namespace

AMurimGhostCamera::AMurimGhostCamera()
{
	PrimaryActorTick.bCanEverTick = false;

	CollisionSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CollisionSphere"));
	RootComponent = CollisionSphere;
	CollisionSphere->InitSphereRadius(28.0f);
	CollisionSphere->SetCollisionProfileName(MurimCollisionProfiles::GetGhostCameraProfileName());
	CollisionSphere->SetGenerateOverlapEvents(false);
	CollisionSphere->SetHiddenInGame(true);

	CameraComponent = CreateDefaultSubobject<UCameraComponent>(TEXT("CameraComponent"));
	CameraComponent->SetupAttachment(CollisionSphere);
	CameraComponent->SetRelativeLocation(FVector::ZeroVector);
	CameraComponent->SetRelativeRotation(FRotator::ZeroRotator);
	CameraComponent->SetFieldOfView(75.0f);
	CameraComponent->bUsePawnControlRotation = false;
}

void AMurimGhostCamera::BeginPlay()
{
	Super::BeginPlay();

	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	UMurimConfigFileLoader::LoadGhostCameraConfig(LoadedCamConfig);
	UMurimConfigFileLoader::LoadShuangjinBoundsConfig(LoadedBoundsConfig);
	CameraModel.Configure(LoadedCamConfig, LoadedBoundsConfig);

	if (CollisionSphere)
	{
		CollisionSphere->SetSphereRadius(static_cast<float>(LoadedCamConfig.CollisionSphereRadiusCm));
	}
	if (CameraComponent)
	{
		CameraComponent->SetFieldOfView(static_cast<float>(LoadedCamConfig.FovDeg));
	}

	const FMurimGhostCameraPose& InitPose = CameraModel.GetPose();
	LastSafePosCm = FVector(InitPose.PositionCm.X, InitPose.PositionCm.Y, InitPose.PositionCm.Z);
	SetTitleDriftMode(bTitleDriftMode, TitleElapsedSec);
}

void AMurimGhostCamera::LoadBakedAirLinks()
{
	bAirLinksLoaded = true;
	BakedAirLinks.Reset();
	if (UMurimConfigFileLoader::LoadShuangjinAirLinks(BakedAirLinks) && !BakedAirLinks.IsEmpty())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (TActorIterator<AMurimCityFallbackDataActor> It(World); It; ++It)
	{
		const AMurimCityFallbackDataActor* Fallback = *It;
		if (!Fallback || Fallback->FallbackAirLinks.IsEmpty())
		{
			continue;
		}
		for (const FMurimCookedAirLinkRecord& Rec : Fallback->FallbackAirLinks)
		{
			if (Rec.PointsCm.Num() < 2)
			{
				continue;
			}
			FMurimAirLinkSpec Spec;
			Spec.Id = Rec.Id;
			Spec.PointsCm = Rec.PointsCm;
			BakedAirLinks.Add(MoveTemp(Spec));
		}
		break;
	}
	BakedAirLinks.Sort([](const FMurimAirLinkSpec& A, const FMurimAirLinkSpec& B) { return A.Id < B.Id; });
}

void AMurimGhostCamera::ApplyTitleDriftPose()
{
	FMurimVec3 DriftPos;
	double DriftYaw = 0.0;
	double DriftPitch = 0.0;
	CameraModel.EvaluateTitleDrift(TitleElapsedSec, DriftPos, DriftYaw, DriftPitch);
	TitleDriftPose.PositionCm = DriftPos;
	TitleDriftPose.YawDeg = DriftYaw;
	TitleDriftPose.PitchDeg = DriftPitch;
	TitleDriftPose.bInHomeTransition = false;
	SetActorLocationAndRotation(FVector(DriftPos.X, DriftPos.Y, DriftPos.Z), FRotator(DriftPitch, DriftYaw, 0.0));
}

void AMurimGhostCamera::SetTitleDriftMode(bool bEnable, double InitialElapsedSec)
{
	bTitleDriftMode = bEnable;
	bHomeRouteActive = false;
	HomePathPointsCm.Reset();
	TitleElapsedSec = FMath::Max(0.0, InitialElapsedSec);
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();

	if (bTitleDriftMode)
	{
		ApplyTitleDriftPose();
	}
	else
	{
		const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
		LastSafePosCm = FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
		SetActorLocationAndRotation(LastSafePosCm, FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0));
	}
}

void AMurimGhostCamera::SnapToHome(double SavedBaseFlightSpeedCmPerSec)
{
	bTitleDriftMode = false;
	bHomeRouteActive = false;
	HomePathPointsCm.Reset();
	CameraModel.SnapToHome(SavedBaseFlightSpeedCmPerSec);
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();
	const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
	LastSafePosCm = FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
	SetActorLocationAndRotation(LastSafePosCm, FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
}

void AMurimGhostCamera::SetActiveSessionSpeed(double SpeedCmPerSec)
{
	CameraModel.SetActiveSessionSpeed(SpeedCmPerSec);
}

void AMurimGhostCamera::ResetCameraMotion()
{
	bHomeRouteActive = false;
	HomePathPointsCm.Reset();
	CameraModel.ResetMotion();
}

void AMurimGhostCamera::RequestHomeTransition()
{
	if (bTitleDriftMode)
	{
		return;
	}
	const FMurimGhostCameraPose& CurPose = CameraModel.GetPose();
	const FVector StartPosCm(CurPose.PositionCm.X, CurPose.PositionCm.Y, CurPose.PositionCm.Z);
	const FMurimVec3 HomeVec = CameraModel.GetCameraConfig().HomePosCm;
	const FVector HomePosCm = ClampPointToBounds(FVector(HomeVec.X, HomeVec.Y, HomeVec.Z));

	HomeStartYawDeg = CurPose.YawDeg;
	HomeStartPitchDeg = CurPose.PitchDeg;
	HomeElapsedSec = 0.0;
	HomeLastArcDistCm = 0.0;

	CameraModel.RequestHomeTransition();
	PlanHomeRoute(StartPosCm, HomePosCm);
	bHomeRouteActive = true;
}

FVector AMurimGhostCamera::ClampPointToBounds(const FVector& PointCm) const
{
	const FMurimShuangjinBoundsConfig& B = CameraModel.GetBoundsConfig();
	return FVector(FMath::Clamp(static_cast<double>(PointCm.X), B.PlayableMinXCm, B.PlayableMaxXCm),
	               FMath::Clamp(static_cast<double>(PointCm.Y), B.PlayableMinYCm, B.PlayableMaxYCm),
	               FMath::Clamp(static_cast<double>(PointCm.Z), B.MinWaterClearanceCm, B.SkyCeilingZCm));
}

bool AMurimGhostCamera::IsPointValidAndUnblocked(const FVector& PointCm) const
{
	if (!FMath::IsFinite(PointCm.X) || !FMath::IsFinite(PointCm.Y) || !FMath::IsFinite(PointCm.Z))
	{
		return false;
	}
	const FMurimShuangjinBoundsConfig& B = CameraModel.GetBoundsConfig();
	if (PointCm.X < B.PlayableMinXCm - 0.1 || PointCm.X > B.PlayableMaxXCm + 0.1 ||
	    PointCm.Y < B.PlayableMinYCm - 0.1 || PointCm.Y > B.PlayableMaxYCm + 0.1 ||
	    PointCm.Z < B.MinWaterClearanceCm - 0.1 || PointCm.Z > B.SkyCeilingZCm + 0.1)
	{
		return false;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return true;
	}
	const float RadiusCm =
	    FMath::Max(1.0f, static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm) - 0.5f);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimGhostCameraOverlapCheck), false);
	Params.AddIgnoredActor(this);
	return !World->OverlapBlockingTestByChannel(PointCm, FQuat::Identity, ECC_MurimGhostCamera, Sphere, Params);
}

bool AMurimGhostCamera::IsSegmentClear(const FVector& StartCm, const FVector& EndCm) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return true;
	}
	const double TotalDist = FVector::Dist(StartCm, EndCm);
	if (TotalDist <= 1e-3)
	{
		return IsPointValidAndUnblocked(EndCm);
	}
	const float RadiusCm = static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimGhostHomeClearCheck), false);
	Params.AddIgnoredActor(this);

	const int32 Steps = FMath::Max(1, FMath::CeilToInt(TotalDist / MaxGhostSweepChunkCm));
	FVector Prev = StartCm;
	for (int32 s = 1; s <= Steps; ++s)
	{
		const FVector Next = FMath::Lerp(StartCm, EndCm, static_cast<double>(s) / static_cast<double>(Steps));
		FHitResult Hit;
		if (World->SweepSingleByChannel(Hit, Prev, Next, FQuat::Identity, ECC_MurimGhostCamera, Sphere, Params))
		{
			return false;
		}
		Prev = Next;
	}
	return true;
}

bool AMurimGhostCamera::BuildAirLinkChain(const FVector& StartPosCm, const FVector& HomePosCm,
                                          TArray<FVector>& OutChain) const
{
	if (BakedAirLinks.IsEmpty())
	{
		return false;
	}

	TArray<FAirGraphNode> Nodes;
	Nodes.Add(FAirGraphNode{StartPosCm, TEXT("__START__"), TEXT(""), false, {}});
	Nodes.Add(FAirGraphNode{HomePosCm, TEXT("__HOME__"), TEXT("~"), false, {}});

	TMap<FString, TArray<int32>> LogicalNodeBuckets;
	for (const FMurimAirLinkSpec& Link : BakedAirLinks)
	{
		int32 PrevIdx = INDEX_NONE;
		for (int32 k = 0; k < Link.PointsCm.Num(); ++k)
		{
			const int32 CurIdx = Nodes.Num();
			FAirGraphNode Node;
			Node.PosCm = ClampPointToBounds(Link.PointsCm[k]);
			Node.TieId = FString::Printf(TEXT("%s_%02d"), *Link.Id, k);
			if (k == 0 && !Link.FromNode.IsEmpty())
			{
				Node.NodeKey = Link.FromNode;
				Node.bIsFromNode = true;
				LogicalNodeBuckets.FindOrAdd(Link.FromNode).Add(CurIdx);
			}
			else if (k == Link.PointsCm.Num() - 1 && !Link.ToNode.IsEmpty())
			{
				Node.NodeKey = Link.ToNode;
				LogicalNodeBuckets.FindOrAdd(Link.ToNode).Add(CurIdx);
			}
			Nodes.Add(MoveTemp(Node));

			if (PrevIdx != INDEX_NONE && IsSegmentClear(Nodes[PrevIdx].PosCm, Nodes[CurIdx].PosCm))
			{
				AddUndirectedEdge(Nodes, PrevIdx, CurIdx);
			}
			PrevIdx = CurIdx;
		}
	}

	const auto IsClearFn = [this](const FVector& A, const FVector& B) { return IsSegmentClear(A, B); };
	ConnectLogicalAirJunctions(Nodes, LogicalNodeBuckets, IsClearFn);
	ConnectEndpointToNearestNodes(Nodes, 0, StartPosCm, IsClearFn);
	ConnectEndpointToNearestNodes(Nodes, 1, HomePosCm, IsClearFn);

	return RunShortestPathDijkstra(Nodes, 0, 1, OutChain);
}

void AMurimGhostCamera::PrunePathByLineOfSight(const TArray<FVector>& InChain, TArray<FVector>& OutPruned) const
{
	OutPruned.Reset();
	if (InChain.Num() < 2)
	{
		OutPruned = InChain;
		return;
	}
	int32 Cur = 0;
	OutPruned.Add(InChain[0]);
	while (Cur < InChain.Num() - 1)
	{
		int32 BestNext = Cur + 1;
		for (int32 Cand = InChain.Num() - 1; Cand > Cur + 1; --Cand)
		{
			if (IsSegmentClear(InChain[Cur], InChain[Cand]))
			{
				BestNext = Cand;
				break;
			}
		}
		OutPruned.Add(InChain[BestNext]);
		Cur = BestNext;
	}
}

void AMurimGhostCamera::PlanHomeRoute(const FVector& StartPosCm, const FVector& HomePosCm)
{
	HomePathPointsCm.Reset();
	HomePathCumDistCm.Reset();
	HomeTotalLengthCm = 0.0;

	if (IsSegmentClear(StartPosCm, HomePosCm))
	{
		HomePathPointsCm.Add(StartPosCm);
		HomePathPointsCm.Add(HomePosCm);
	}
	else
	{
		if (!bAirLinksLoaded)
		{
			LoadBakedAirLinks();
		}
		TArray<FVector> RawChain;
		if (BuildAirLinkChain(StartPosCm, HomePosCm, RawChain))
		{
			PrunePathByLineOfSight(RawChain, HomePathPointsCm);
		}
		else
		{
			HomePathPointsCm.Add(StartPosCm);
			HomePathPointsCm.Add(HomePosCm);
		}
	}

	HomePathCumDistCm.Reserve(HomePathPointsCm.Num());
	double Acc = 0.0;
	HomePathCumDistCm.Add(0.0);
	for (int32 i = 1; i < HomePathPointsCm.Num(); ++i)
	{
		Acc += FVector::Dist(HomePathPointsCm[i - 1], HomePathPointsCm[i]);
		HomePathCumDistCm.Add(Acc);
	}
	HomeTotalLengthCm = Acc;
}

FVector AMurimGhostCamera::SampleHomePathAtArcLength(double ArcDistCm) const
{
	if (HomePathPointsCm.IsEmpty())
	{
		return GetActorLocation();
	}
	if (HomePathPointsCm.Num() == 1 || ArcDistCm <= 0.0)
	{
		return HomePathPointsCm[0];
	}
	if (ArcDistCm >= HomeTotalLengthCm)
	{
		return HomePathPointsCm.Last();
	}
	for (int32 i = 1; i < HomePathPointsCm.Num(); ++i)
	{
		if (ArcDistCm <= HomePathCumDistCm[i])
		{
			const double SegStart = HomePathCumDistCm[i - 1];
			const double SegLen = FMath::Max(1e-6, HomePathCumDistCm[i] - SegStart);
			const double LocalT = FMath::Clamp((ArcDistCm - SegStart) / SegLen, 0.0, 1.0);
			return FMath::Lerp(HomePathPointsCm[i - 1], HomePathPointsCm[i], LocalT);
		}
	}
	return HomePathPointsCm.Last();
}

void AMurimGhostCamera::StepHomeRoute(float DeltaSeconds, const FMurimGhostCameraInput& Input)
{
	if (Input.bPaused)
	{
		ActiveDoorTarget = FMurimDoorTargetInfo{};
		ActiveDoorActor.Reset();
		return;
	}

	const FMurimGhostCameraConfig& CamCfg = CameraModel.GetCameraConfig();
	const double FrameDt = FMath::Clamp(static_cast<double>(DeltaSeconds), 0.0, CamCfg.MaxFrameDtSec);
	const double Dur = CamCfg.HomeTransitionDurationSec > 1e-4 ? CamCfg.HomeTransitionDurationSec : 0.85;
	HomeElapsedSec += FrameDt;

	const double RawT = FMath::Clamp(HomeElapsedSec / Dur, 0.0, 1.0);
	const double Alpha = MurimCoreMath::Smootherstep01(RawT);
	const double TargetArcDist = Alpha * HomeTotalLengthCm;

	// Sweep every crossed segment including intermediate turns even on a long frame.
	FVector CurPos = GetActorLocation();
	for (int32 i = 1; i < HomePathPointsCm.Num(); ++i)
	{
		if (HomePathCumDistCm[i] > HomeLastArcDistCm + 1e-3 && HomePathCumDistCm[i] < TargetArcDist - 1e-3)
		{
			FVector TurnResolved = CurPos;
			ResolveSweepAndSlide(CurPos, HomePathPointsCm[i], TurnResolved);
			CurPos = TurnResolved;
		}
	}
	const FVector FinalTarget = SampleHomePathAtArcLength(TargetArcDist);
	FVector ResolvedPos = CurPos;
	ResolveSweepAndSlide(CurPos, FinalTarget, ResolvedPos);
	HomeLastArcDistCm = TargetArcDist;

	const double YawDelta = MurimCoreMath::ShortestAngleDeltaDeg(HomeStartYawDeg, CamCfg.HomeYawDeg);
	const double NewYaw = MurimCoreMath::WrapAngle360(HomeStartYawDeg + YawDelta * Alpha);
	const double NewPitch = FMath::Clamp(MurimCoreMath::Lerp(HomeStartPitchDeg, CamCfg.HomePitchDeg, Alpha),
	                                     CamCfg.MinPitchDeg, CamCfg.MaxPitchDeg);

	const bool bStillActive = RawT < 1.0;
	bHomeRouteActive = bStillActive;
	if (!bStillActive)
	{
		HomePathPointsCm.Reset();
	}

	LastSafePosCm = ResolvedPos;
	CameraModel.CommitResolvedPose(FMurimVec3{ResolvedPos.X, ResolvedPos.Y, ResolvedPos.Z}, NewYaw, NewPitch,
	                               bStillActive);
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	SetActorLocationAndRotation(FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z),
	                            FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
}

void AMurimGhostCamera::StepCamera(float DeltaSeconds, const FMurimGhostCameraInput& Input)
{
	if (bTitleDriftMode)
	{
		StepTitleDrift(DeltaSeconds);
		return;
	}

	if (bHomeRouteActive)
	{
		if (HasManualCameraInput(Input) && !Input.bPaused)
		{
			// Cancel immediately from resolved pose on manual look/flight with zero snap.
			bHomeRouteActive = false;
			HomePathPointsCm.Reset();
			const FMurimGhostCameraPose& CurPose = CameraModel.GetPose();
			CameraModel.CommitResolvedPose(CurPose.PositionCm, CurPose.YawDeg, CurPose.PitchDeg, false);
		}
		else
		{
			StepHomeRoute(DeltaSeconds, Input);
			return;
		}
	}

	const FVector StartPosCm = GetActorLocation();
	const FMurimVec3 DesiredVec = CameraModel.Step(DeltaSeconds, Input);
	const FVector DesiredPosCm(DesiredVec.X, DesiredVec.Y, DesiredVec.Z);

	FVector ResolvedPosCm = DesiredPosCm;
	ResolveSweepAndSlide(StartPosCm, DesiredPosCm, ResolvedPosCm);
	LastSafePosCm = ResolvedPosCm;

	CameraModel.CommitResolvedPosition(FMurimVec3{ResolvedPosCm.X, ResolvedPosCm.Y, ResolvedPosCm.Z});
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	SetActorLocationAndRotation(FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z),
	                            FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));

	if (Input.bPaused)
	{
		ActiveDoorTarget = FMurimDoorTargetInfo{};
		ActiveDoorActor.Reset();
	}
	else
	{
		RefreshDoorInteractTarget();
	}
}

void AMurimGhostCamera::StepTitleDrift(float DeltaSeconds)
{
	const double ClampedDt =
	    FMath::Clamp(static_cast<double>(DeltaSeconds), 0.0, CameraModel.GetCameraConfig().MaxFrameDtSec);
	TitleElapsedSec += ClampedDt;
	ApplyTitleDriftPose();
}

void AMurimGhostCamera::ResolveSweepChunk(const FVector& StartPosCm, const FVector& DesiredPosCm,
                                          FVector& OutResolvedCm) const
{
	OutResolvedCm = DesiredPosCm;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const float RadiusCm = static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm);
	const int32 MaxIterations = FMath::Clamp(CameraModel.GetCameraConfig().MaxSlideIterations, 1, 3);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimGhostCameraSweep), false);
	Params.AddIgnoredActor(this);

	FVector CurrentPos = StartPosCm;
	FVector RemainingDelta = DesiredPosCm - StartPosCm;

	for (int32 Iter = 0; Iter < MaxIterations; ++Iter)
	{
		if (RemainingDelta.SizeSquared() <= 1e-6)
		{
			break;
		}

		FHitResult Hit;
		if (!World->SweepSingleByChannel(Hit, CurrentPos, CurrentPos + RemainingDelta, FQuat::Identity,
		                                 ECC_MurimGhostCamera, Sphere, Params))
		{
			CurrentPos += RemainingDelta;
			break;
		}

		if (Hit.bStartPenetrating && Hit.PenetrationDepth > 0.0f)
		{
			CurrentPos += Hit.Normal * (Hit.PenetrationDepth + 0.1f);
			RemainingDelta = FVector::VectorPlaneProject(RemainingDelta, Hit.Normal);
			continue;
		}

		const float SafeTime = FMath::Max(0.0f, Hit.Time - 0.005f);
		CurrentPos += RemainingDelta * SafeTime;
		const FVector Leftover = RemainingDelta * (1.0f - SafeTime);
		RemainingDelta = FVector::VectorPlaneProject(Leftover, Hit.Normal);
	}

	OutResolvedCm = CurrentPos;
}

void AMurimGhostCamera::ResolveSweepAndSlide(const FVector& StartPosCm, const FVector& DesiredPosCm,
                                             FVector& OutResolvedCm) const
{
	const FVector SafeFallback = IsPointValidAndUnblocked(StartPosCm) ? ClampPointToBounds(StartPosCm) : LastSafePosCm;
	const FVector ClampedDesired = ClampPointToBounds(DesiredPosCm);
	const double TotalDist = FVector::Dist(StartPosCm, ClampedDesired);
	if (TotalDist <= 1e-6)
	{
		OutResolvedCm = IsPointValidAndUnblocked(ClampedDesired) ? ClampedDesired : SafeFallback;
		return;
	}

	const int32 Chunks = FMath::Max(1, FMath::CeilToInt(TotalDist / MaxGhostSweepChunkCm));
	FVector CurPos = StartPosCm;
	for (int32 c = 1; c <= Chunks; ++c)
	{
		const FVector StepGoal =
		    FMath::Lerp(StartPosCm, ClampedDesired, static_cast<double>(c) / static_cast<double>(Chunks));
		FVector ChunkResolved = CurPos;
		ResolveSweepChunk(CurPos, StepGoal, ChunkResolved);
		ChunkResolved = ClampPointToBounds(ChunkResolved);
		// Post-resolve penetration & bounds recheck (§2.3): keep last safe point if invalid.
		if (!IsPointValidAndUnblocked(ChunkResolved))
		{
			OutResolvedCm = IsPointValidAndUnblocked(CurPos) ? ClampPointToBounds(CurPos) : SafeFallback;
			return;
		}
		CurPos = ChunkResolved;
	}

	OutResolvedCm = CurPos;
}

void AMurimGhostCamera::RefreshDoorInteractTarget()
{
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();

	UWorld* World = GetWorld();
	if (!World || bTitleDriftMode)
	{
		return;
	}

	const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
	const FVector EyeStart(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
	const FVector LookDir = FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0).Vector();
	const double ReachCm = CameraModel.GetCameraConfig().DoorInteractReachCm;
	const FVector TraceEnd = EyeStart + LookDir * ReachCm;

	FCollisionQueryParams InteractParams(SCENE_QUERY_STAT(MurimDoorInteractTrace), false);
	InteractParams.AddIgnoredActor(this);

	FHitResult DoorHit;
	if (!World->LineTraceSingleByChannel(DoorHit, EyeStart, TraceEnd, ECC_MurimInteractable, InteractParams))
	{
		return;
	}

	AMurimDoorActor* HitDoor = Cast<AMurimDoorActor>(DoorHit.GetActor());
	if (!HitDoor || HitDoor->ActorHasTag(MurimSceneTags::OpenStorefront))
	{
		return;
	}
	if (const UMurimDoorRegistrySubsystem* Registry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
	{
		if (Registry->IsOpenStorefrontAperture(HitDoor))
		{
			return;
		}
	}

	FCollisionQueryParams VisParams(SCENE_QUERY_STAT(MurimDoorOcclusionTrace), false);
	VisParams.AddIgnoredActor(this);

	FHitResult VisHit;
	const FVector VisEnd = DoorHit.ImpactPoint + LookDir * 2.0;
	if (World->LineTraceSingleByChannel(VisHit, EyeStart, VisEnd, ECC_Visibility, VisParams))
	{
		if (VisHit.GetActor() != HitDoor && VisHit.Distance + 5.0 < DoorHit.Distance)
		{
			return;
		}
	}

	ActiveDoorActor = HitDoor;
	ActiveDoorTarget.bHasTarget = true;
	ActiveDoorTarget.DoorId = HitDoor->GetDoorId();
	ActiveDoorTarget.TargetState = HitDoor->GetDoorModel().GetTargetState();
	ActiveDoorTarget.bIsAnimating = HitDoor->GetDoorModel().IsMoving();
	ActiveDoorTarget.PromptVerb = HitDoor->GetPromptVerb();
}

bool AMurimGhostCamera::NudgeClearOfClosingDoor(const FVector& PreferredNormalCm, const FVector& LateralTangentCm,
                                                double DistanceCm)
{
	if (bTitleDriftMode || DistanceCm <= 0.0)
	{
		return false;
	}

	const FVector StartPos = GetActorLocation();
	const FVector NormDir = PreferredNormalCm.GetSafeNormal() * DistanceCm;
	const FVector LatDir = LateralTangentCm.GetSafeNormal() * DistanceCm;
	const FVector Candidates[4] = {NormDir, -NormDir, LatDir, -LatDir};

	UWorld* World = GetWorld();
	const float RadiusCm = static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimDoorNudgeSweep), false);
	Params.AddIgnoredActor(this);

	for (const FVector& Delta : Candidates)
	{
		if (Delta.IsNearlyZero())
		{
			continue;
		}
		FHitResult Hit;
		if (!World || !World->SweepSingleByChannel(Hit, StartPos, StartPos + Delta, FQuat::Identity,
		                                           ECC_MurimGhostCamera, Sphere, Params))
		{
			const FVector Nudged = ClampPointToBounds(StartPos + Delta);
			if (!IsPointValidAndUnblocked(Nudged))
			{
				continue;
			}
			LastSafePosCm = Nudged;
			CameraModel.CommitResolvedPosition(FMurimVec3{Nudged.X, Nudged.Y, Nudged.Z});
			const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
			SetActorLocation(FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z));
			return true;
		}
	}
	return false;
}

#if !UE_BUILD_SHIPPING
void AMurimGhostCamera::SetCameraPoseForPlaytest(double XCm, double YCm, double ZCm, double YawDeg, double PitchDeg)
{
	bTitleDriftMode = false;
	bHomeRouteActive = false;
	HomePathPointsCm.Reset();
	CameraModel.SetPoseForTest(FMurimVec3{XCm, YCm, ZCm}, YawDeg, PitchDeg);
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	LastSafePosCm = FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z);
	SetActorLocationAndRotation(LastSafePosCm, FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
}

void AMurimGhostCamera::SetAirLinksForTest(const TArray<FMurimAirLinkSpec>& InLinks)
{
	bAirLinksLoaded = true;
	BakedAirLinks = InLinks;
	BakedAirLinks.Sort([](const FMurimAirLinkSpec& A, const FMurimAirLinkSpec& B) { return A.Id < B.Id; });
}

bool AMurimGhostCamera::StepPlaytestRouteTowards(const FVector& TargetPosCm, double SpeedCmPerSec, double DeltaSeconds,
                                                 bool& OutHadBlockingHit, bool bKeepFacing)
{
	OutHadBlockingHit = false;
	if (bTitleDriftMode)
	{
		return false;
	}
	bHomeRouteActive = false;
	HomePathPointsCm.Reset();

	const FMurimGhostCameraPose& CurPose = CameraModel.GetPose();
	const FVector StartPosCm(CurPose.PositionCm.X, CurPose.PositionCm.Y, CurPose.PositionCm.Z);
	const FVector Delta = TargetPosCm - StartPosCm;
	const double Dist = Delta.Size();
	if (Dist <= 1e-3)
	{
		return false;
	}

	const double SafeDt = FMath::Clamp(DeltaSeconds, 0.001, 0.1);
	const double StepDist = FMath::Min(Dist, FMath::Max(1.0, SpeedCmPerSec) * SafeDt);
	const FVector DesiredPosCm = StartPosCm + Delta.GetSafeNormal() * StepDist;

	FVector ResolvedPosCm = DesiredPosCm;
	ResolveSweepAndSlide(StartPosCm, DesiredPosCm, ResolvedPosCm);
	OutHadBlockingHit = (FVector::Dist(ResolvedPosCm, DesiredPosCm) > 1.0);
	LastSafePosCm = ResolvedPosCm;

	const FRotator LookRot = Delta.Rotation();
	const double TargetYawDeg = bKeepFacing ? CurPose.YawDeg : static_cast<double>(LookRot.Yaw);
	const double TargetPitchDeg =
	    bKeepFacing ? CurPose.PitchDeg : FMath::Clamp(static_cast<double>(LookRot.Pitch), -85.0, 85.0);

	CameraModel.CommitResolvedPose(FMurimVec3{ResolvedPosCm.X, ResolvedPosCm.Y, ResolvedPosCm.Z}, TargetYawDeg,
	                               TargetPitchDeg, false);
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	SetActorLocationAndRotation(FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z),
	                            FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
	return FVector::DistSquared(StartPosCm, ResolvedPosCm) > 1e-4;
}
#endif
