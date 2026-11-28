from sklearn.cluster import AffinityPropagation
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import euclidean_distances
import numpy as np

DIMENSIONS = ('depth', 'width', 'lines')


def calculate(data):
    rows=data['references']
    values=[[r[k] for k in ('depth','width','lines')] for r in rows]
    scale=StandardScaler().fit(values)
    vectors=scale.transform(values)
    model=AffinityPropagation(damping=.82, random_state=24, max_iter=400).fit(vectors)
    centers=model.cluster_centers_indices_
    if len(centers)==0 or model.n_iter_>=model.max_iter:
        raise ValueError('代表样传播未收敛')
    query=scale.transform([[data['query'][k] for k in ('depth','width','lines')]])
    cluster=int(euclidean_distances(query,vectors[centers]).argmin())
    return {'exemplar':rows[int(centers[cluster])]['code'],'group_size':int(np.sum(model.labels_==cluster)),
            'clusters':len(centers),'reference_count':len(rows)}


def rank_flags(query, references):
    """按旗号比较：签认旧样先在标准化空间定标，再取每条旗面最近的旧样距离。

    返回按距离升序排列的候选旗面，距离相同则按旗号排序，保证复核结果可复现。
    """
    rows=[r for r in references if r['signed']]
    if not rows:
        return []
    values=[[r[k] for k in DIMENSIONS] for r in rows]
    scale=StandardScaler().fit(values)
    vectors=scale.transform(values)
    distances=euclidean_distances(scale.transform([[query[k] for k in DIMENSIONS]]), vectors)[0]
    per_flag={}
    for row, distance in zip(rows, distances):
        distance=float(distance)
        current=per_flag.get(row['flag'])
        if current is None or distance < current['distance']:
            per_flag[row['flag']]={'flag':row['flag'], 'distance':distance, 'sample':row['code']}
    return sorted(per_flag.values(), key=lambda item: (item['distance'], item['flag']))
